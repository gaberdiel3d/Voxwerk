# Arbeitsstand und Merkzettel

> **Zur Benennung:** Bis zum 14.11.2026 hieß das Programm *Strukturoptimierer* (Paket `strukturoptimierer`). Es heißt **Voxwerk** (Paket und Befehl `voxwerk` seit dem 15.11.2026, Umgebungsvariablen `VOXWERK_*` und Datenordner `voxwerk` seit dem 22.11.2026). Ältere Abschnitte unten nennen noch den alten Namen; das ist Geschichte und wurde nicht umgeschrieben.


Mein Arbeitsdokument. Es beantwortet drei Fragen:

1. **Was ist fertig und was fehlt?** -- je Meilenstein, abgeglichen gegen
   `konzept.md`, nicht gegen mein Gedaechtnis.
2. **Welche Fehler habe ich gemacht und was folgt daraus?** -- damit sich
   dieselbe Art Fehler nicht wiederholt.
3. **Was fällt mir auf, ist aber gerade nicht dran?** -- damit es nicht
   verloren geht und nicht den laufenden Schritt aufhaelt.

Abgrenzung zu den Nachbardokumenten: `befunde.md` haelt **Messwerte und offene
Punkte am Konzept** fest, `umgebung.md` die **Umgebung**. Hier steht, wo die
Arbeit steht und was ich mir selbst merken muss.

Regel für mich: **Vor jeder Fortschrittsmeldung an den Nutzer hier
nachsehen.** Am 03.10. habe ich aus dem Gedaechtnis "nur noch zwei Punkte"
gemeldet, obwohl fuenf offen waren -- das war der Anlass für dieses Dokument.

---

## Stand je Meilenstein

### M0 Grundlagen und Spike-Tests -- abgeschlossen

| Spike | Stand |
|---|---|
| A Loeser | gelaufen; AMG mit Starrkörpermoden gewinnt, 18,2 s bei 153.600 Elementen |
| C CalculiX und orthotropes Material | bestanden, Abweichung 0,0000 % (Grenze 1 %) |
| D Netz | bestanden, Bohrung nach Boolean 6,0042 mm bei 6,000 mm Soll |
| E pyMOTO als Geruest | bestanden, Zonen gehen, Gradiententest 0/178 ausserhalb der Toleranz |

Abnahme verlangte "Framework, Loeser und Gittergroesse entschieden":
pyMOTO, AMG, bis etwa 150.000 Elemente (speicherbegrenzt).

### M1 Isotroper 3D-Kern -- abgeschlossen

**Fertig:**

- [x] `core/problem.py`: Gitter, Zonen, Lastfall, DruckerVorgaben, Zielvorgabe, Aufgabe
- [x] `material/`: orthotrope Kennwerte, Konstitutivmatrix, E(alpha), Werkstoffprofil
- [x] `fem/hexaeder.py`: H8 mit 2x2x2 Gauss-Punkten
- [x] `fem/operator.py`: Zusammenbau, Elementenergie, Reaktionskraefte
- [x] `fem/loeser.py`: direkt und AMG hinter einer Schnittstelle
- [x] `fem/lasten.py`: verteilte Knotenkräfte aus Kraft und Moment
- [x] `geometry_in/druckkoordinaten.py`: Drehung, Prüfung der Bettflaeche
- [x] `geometry_in/voxel.py`: Gitteraufbau, Voxelisierung
- [x] `geometry_in/auswahl.py`: Zylinder, Ebene, Marker, Hohlzylinder, Quader
- [x] `config/`: Konfiguration und Materialprofile lesen und prüfen

**Offen:**

- [x] `geometry_in/laden.py`: STL über trimesh, STEP über Gmsh, Längeneinheit
      aus der Datei gelesen. STL trägt keine -- deshalb OP-8, ein neues Feld
      `bauraum.einheit`
- [x] Aufbauschritt `geometry_in/aufbau.py`: Konfiguration + Geometrie ->
      `Aufgabe`, mit den Pruefregeln, die Geometrie brauchen. **Der erste
      vollstaendige Lauf von der YAML-Datei bis zur geloesten Verschiebung
      läuft** (`test_die_aufgabe_laesst_sich_loesen`)
- [x] Kragbalken gegen Timoshenko als Test: Verhältnis 0,8605 -> 0,9507 ->
      0,9781 bei 351 / 1.875 / 11.907 Freiheitsgraden
- [x] Gradiententest gegen Differenzenquotient, isotrop und orthotrop, mit und
      ohne Zonen; dafür `nachgiebigkeit_und_ableitung` im Operator
- [x] Vergleich mit CalculiX auf demselben Modell: Abweichung 1,3e-7, das ist
      die Druckgenauigkeit der .dat-Datei. Adapter in `validation/calculix.py`
- [x] **OP-1 beziffert**: starre Wandung macht das Bauteil 36 % steifer und
      zeigt am Lager ein Fuenftel der Beanspruchung

**M1 ist damit abgeschlossen.** Alle Pflichttests und Abnahmekriterien des
Konzepts sind erfuellt.

### M2 Filter, Projektion, Mindestgröße, Zielmasse -- abgeschlossen

**Fertig:**

- [x] `design/stufen.py`: Dichtefilter (anisotroper Kegel), Heaviside-Projektion
      mit Fortsetzung, Zonenmaske, Entwurfskette -- jede Stufe mit
      `forward`/`backward` und eigenem Gradiententest
- [x] **OP-3 erledigt**: Der Filter läuft als Faltung statt als Matrix.
      28 MB statt 255 MB, 8,8 ms je Richtung bei 153.600 Elementen. Geprueft
      gegen die ausgeschriebene Matrix aus der Konzeptformel (1e-12).
      `FilterConv` von pyMOTO wird dafür nicht gebraucht
- [x] `design/mindestgroesse.py`: Messung je Schicht per Distanztransformation,
      gegen handgerechnete Formen geprueft; Fehler einseitig nach unten und
      hoechstens h geteilt durch die Verfeinerung
- [x] `optimize/funktionale.py`: Nachgiebigkeit und Volumen samt Ableitungen
      nach den Entwurfsvariablen (Schritte 6 und 7 des Konzepts)
- [x] `optimize/optimierer.py`: MMA aus pyMOTO über `step(x, g, dg)`, OC mit
      Bisektion auf das echte Volumen. Beide gegen eine Aufgabe mit
      geschlossener Lösung geprueft (1e-6)
- [x] `optimize/schleife.py`: Fortsetzung von p und beta, Abbruch, Protokoll
      als JSON-Zeilen, Checkpoints. Fortsetzen ist mit OC bitgenau, mit MMA
      auf 0,034 genau (Asymptoten-Gedaechtnis)
- [x] Interne Konstanten festgelegt: 150 Iterationen, Abbruch bei 1e-3,
      Grauanteil 0,05, Bewegungsgrenze 0,2, OC-Dämpfung 0,5, x_min 1e-3,
      p von 1 auf 3 in Schritten von 0,5 alle 10 Iterationen (fertig bei 40),
      beta von 1 auf 8 durch Verdopplung alle 25 Iterationen (fertig bei 75)

**Offen:**

- [x] MBB-Balken gegen den Literaturwert. Der passende Vergleich ist Testfall
      **T3** aus Ferrari und Sigmund (2020), c = 199,6 -- die Variante mit
      Projektion und Fortsetzung, also unser Normalbetrieb. Gemessen auf vier
      Gittern: -0,3 % bis -3,9 %, MMA gegen OC 0,99 %. Gegen T1 (ohne jede
      Fortsetzung, c = 252,7) landen wir 13 % besser; das bleibt als
      Beobachtung stehen, siehe `befunde.md`
- [x] Faustregel der Voxelkante (h <= d_min / 3) nachgemessen: bestätigt, ab
      drei Voxelkanten ändert sich nichts Wesentliches mehr
- [x] Zielmasse getroffen -- OC exakt, MMA auf 0,03 % bei genug Nachlauf
- [x] Abnahmetests in `tests/test_m2_abnahme.py`
- [x] Lauf im Literaturaufbau 300 x 100 für T1: 225,2 (MMA) und 229,0 (OC)
      gegenüber 252,7, also -10,9 % und -9,4 %. Der Abstand bleibt auch ohne
      Gitterunterschied; er bleibt als Beobachtung stehen
- [x] Mindestgroessenmessung trennt jetzt zu dünne Stege von abgesprengten
      Bruchstücken. Ohne die Trennung misst sie die Voxelkante
- [x] Die Herleitung R_xy = d_min / 0,59 am Ergebnis geprueft -- im dritten
      Anlauf. Der Mindestdurchmesser wird in jedem Fall eingehalten, beim
      Konzeptwert mit Faktor 2,51. Der Filter wirkt nachweislich (von
      R_xy = 1,2 auf 3,4 steigt der duennste Steg von 2,885 auf 5,029 mm).
      Die Herleitung 0,59 * R_xy ist eine untere Schranke, keine Vorhersage.
      **R_xy bleibt beim Konzeptwert**; die erlaubte einmalige Anpassung wird
      nicht genutzt, Begruendung in `befunde.md`

**M2 ist damit abgeschlossen.** Alle Pflichttests und Abnahmekriterien des
Konzepts sind erfuellt.

### M3 Netz und Nachweis -- abgeschlossen

**Fertig:**

- [x] Lizenzfragen vor M3 geklaert und entschieden (siehe `befunde.md`):
      Gmsh läuft als eigenes Programm, pymeshfix (AGPL) wird nicht benutzt
- [x] `validation/gmsh.py`: Adapter über die Kommandozeile und `.geo`-Skripte.
      STEP-Kenndaten mit exaktem CAD-Volumen, Oberflaechenvernetzung,
      Tetraedernetz, MSH-Leser. Ein Test prueft am Syntaxbaum, dass kein
      `import gmsh` darin steht
- [x] STEP-Import, Testvorrichtungen und Umgebungspruefung auf den Adapter
      umgestellt -- im ganzen Projekt gibt es kein `import gmsh` mehr

- [x] `postprocess/netz.py`: Marching Cubes mit Polster, Flächen nach aussen,
      Taubin, Bisektion auf das geglaettete Netzvolumen, Dichtheitspruefung
- [x] `postprocess/boolean.py`: Bohrungen und Aussenkanten aus dem CAD wieder
      einsetzen, nach der Formel des Konzepts
- [x] `validation/tetraeder_fe.py`: Nachweisrechner, scikit-fem auf
      quadratischen Tetraedern mit derselben orthotropen Matrix wie die
      Optimierung
- [x] `validation/nachweis.py`: Steifigkeit des fertigen Netzes gegen das
      Voxelmodell. Beim Zugstab stimmen beide auf 0,08 % überein; die
      Abweichung am echten Bauteil fällt linear mit der Voxelkante
      (4,97 / 1,57 / 0,97 % bei h = 1,0 / 0,5 / 0,375 mm)
- [x] `manufacturing/mindestdurchmesser.py`: Innenkreis je Schicht über
      shapely (exakt) **und** zu dünne Stellen über die morphologische
      Öffnung -- die Vorschrift des Konzepts allein findet dünne Streben an
      dicken Knoten nicht
- [x] `strength/auswertung.py`: Auswertevorschrift für Spitzenspannungen --
      glaetten, Lasteinleitungszone ausnehmen, Maximum mit Ort
- [x] `report/`: Ausgabedateien (STL, Dichtefeld, Verlauf, Konfiguration mit
      Hash) und der Bericht als eigenstaendige HTML-Seite

**M3 ist damit abgeschlossen.** Alle Pflichttests und Abnahmekriterien des
Konzepts sind erfuellt.

### M4 Materialprofil in der Rechnung -- abgeschlossen (05.10.2026)

- [x] `optimize/lauf.py`: das fehlende Stueck zwischen `geometry_in.baue_aufgabe`
      und der SIMP-Schleife. C kommt aus dem Profil des Nutzers, der
      Filterradius aus dem Mindestdurchmesser des Druckers, der Zielvolumenanteil
      aus der Gewichtsreduktion. Keine Drehung je Element, weil das Bauteil schon
      im Druckkoordinatensystem liegt
- [x] Abnahme `[R]` "Die Form ändert sich nur wenig": nachgemessen in zwei
      Lagen, siehe `befunde.md`. **Die Erwartung trifft im Ergebnis zu, nicht in
      der Begruendung** -- die Form ändert sich merklich (rund 6 % der
      Elemente), aber der Preis liegt bei 0,5 bis 1,0 %
- [x] Nach der Umstellung auf `beta_ende = 16` nachgerechnet: Die Aussage haelt
      und wird schaerfer (Signal zu Restschwankung verdoppelt sich). Berichtigt
      werden musste nur die runde Zahl -- stehend sind es jetzt 1,042 statt
      0,942 Prozent, also knapp über statt knapp unter eins
- [x] Vorfrage: Der Betrag des E-Moduls ändert die Form gar nicht; nur das
      Verhältnis E3/E1 zählt

Offen geblieben, als Entscheidung des Nutzers vorgemerkt: das Abbruchkriterium
der Schleife (siehe Nebenbefund in `befunde.md`) und die dreistufige
Werkstoffeingabe.

### M5 Ueberhang- und Brueckenfilter -- **abgeschlossen** (13.10.2026)

Alle sieben Punkte erledigt, Durchsicht nach dem Verfahren aus `CLAUDE.md`
gelaufen. Sie hat zwei echte Fehler gefunden, die kein Test hätte finden
können -- eine verdrehte Erklaerung von `sqrt(eps)/2` in drei Dateien und
eine ueberholte Quellenangabe --, dazu zwei Herleitungen ohne eigenen Test,
einen irrefuehrenden Namen, zwei fehlende Spike-Verweise und eine
Beschleunigung der Netzprüfung um 3,8 (198,8 auf 51,7 s, Ergebnis
unverändert). Einzelheiten in `befunde.md`, "Durchsicht nach M5".

Offen geblieben und vorgemerkt: die Benennung von N und S im MBB-Vergleich
(braucht die 2D-Arbeit), `beta_ende` mit Filter in der Kette, die
Krümelgrenze an der Dicke statt an der Fläche, und die Mindestgröße als
differenzierbare Nebenbedingung.


Erledigt:

- [x] Die Formulierung gelesen. Langelaar (2017) liegt im Volltext vor und
      bestätigt die Umsetzung Gleichung für Gleichung; die drei Abweichungen
      der Referenzimplementierung sind damit belegt statt vermutet. Langelaar
      (2016), der 3D-Teil, fehlt weiterhin -- die 2017er nennt für 3D aber
      ausdrücklich "5 or 9 elements", was zum Bauen reicht
- [x] `manufacturing/ueberhang.py`: der Ueberhangfilter als Stufe der
      Entwurfskette, mit adjungierter Rueckwaertsrechnung über die Schichten.
      37 Tests, darunter bitgenaue Uebereinstimmung mit pyMOTO bei gleicher
      Einstellung
- [x] Vier Arbeiten des Nutzers durchgesehen und entschieden, was davon
      gebraucht wird (siehe `befunde.md`, "Vier Arbeiten vom Nutzer"). Zwei davon
      brauchen wir nicht, und das ist begruendet festgehalten
- [x] Eine offene Annahme des Konzepts geschlossen: Level-Set steht dort als
      "moeglicher spaeterer Ersatz, falls Glättung Probleme macht \[A\]". Ab M5
      ist das keine freie Option mehr, weil der AM-Filter ein regelmaessiges
      Dichtegitter braucht und ein Level-Set-Modell keines hat. **Das Konzept
      selbst wurde nicht geändert** -- es ist der verbindliche Text des Nutzers;
      die Begruendung steht in `befunde.md` und wäre beim nächsten Durchgang
      mit ihm abzustimmen

Vom Nutzer beigesteuert und noch nicht benutzt:

- **Testteil `examples/Test 1.step`** (06.10.2026). Quader 150 x 25 x 75 mm mit
  drei Bohrungen durch die 25 mm Dicke; ein Körper, 275.850 mm3. Die fehlenden
  5.400 mm3 gegenüber dem vollen Quader sind genau ein Loch von 15 mm und zwei
  von 5 mm -- die Geometrie ist also verstanden, ohne sie oeffnen zu müssen.
  **Randbedingungen laut Nutzer:** die beiden 5-mm-Loecher sind feste Lager, auf
  dem 15-mm-Loch liegt eine Kraft von oben.

  Das ist das erste Teil mit **echter CAD-Geometrie und Bohrungen als
  geschützte Zonen** -- bisher wurde nur an Quadern gerechnet. Es gehört
  deshalb an das Ende von M5 als Abnahmefall, wenn Ueberhangfilter und
  Brückenterm in der Kette haengen, und nicht vorher: Bei 98 Prozent
  Fuellgrad ist viel wegzunehmen, und mit Bohrungen kommt der im Konzept
  genannte offene Punkt dazu (Loecher quer zur Druckrichtung haben oben einen
  Ueberhang, den der Filter an geschützten Waenden nicht entfernt).

  Die Kopie in `examples/` ist nötig, weil das Original unter `ergebnisse/`
  liegt und das Verzeichnis in `.gitignore` steht.

Offen, in dieser Reihenfolge:

1. Mustertest nach Langelaar 3.1 als Abnahmetest des reinen Ueberhangfilters
2. Brückenterm -- eigene Formulierung, in der Literatur gibt es dafür kein
   Gegenstueck; der Mustertest mit Brückenlänge größer null zeigt genau den
   Unterschied
3. ~~Pruefschritt am Netz~~ **erledigt** (`manufacturing/brueckenpruefung.py`,
   16 Tests). Der Befund **beziffert** die ungestützte Fläche, statt sie zu
   bewerten -- genau wie es nach Ranjan et al. nötig ist, die 248 mm2 an einem
   Entwurf fanden, der solche Facetten gar nicht enthalten kann.

   **Eine Frage ist dabei offen und gehört dem Nutzer.** Das Konzept sagt zur
   Länge: "Eine Bruecke ist zulaessig, wenn ihr umschliessendes Rechteck in
   **beiden** Achsrichtungen kuerzer als L ist \[Q\]." Woertlich umgesetzt
   heißt das: Eine Bruecke, die nur 6 mm weit spannt, aber 12 mm **entlang**
   ihrer Auflager breit ist, gilt als zu lang -- obwohl das Filament nur 6 mm
   frei liegt. Physikalisch zählt die Spannweite, nicht die Breite.

   Umgesetzt ist die woertliche Fassung, weil das Konzept verbindlich ist und
   sich auf den Quellcode von OrcaSlicer beruft. Die Alternative wäre, nur
   entlang der ermittelten Brueckenrichtung zu messen; die Richtung wird
   ohnehin berechnet. Beim Testen musste die Bauteiltiefe eigens kleiner als L
   gewaehlt werden, sonst hätte jede Bruecke schon wegen der Tiefe
   angeschlagen -- das ist ein Hinweis darauf, dass die Frage praktisch wird.
4. ~~Den Filter in die Entwurfskette und die Schleife haengen~~ **erledigt**
   (9 Tests in `test_kette_mit_filter.py`). Die Kette lautet jetzt
   Dichtefilter, Projektion, Ueberhang- und Brueckenfilter, Zonenmaske.

   Drei Dinge kamen dabei ans Licht, die ohne den Einbau verborgen geblieben
   waeren:

   * **Die Volumenstufe war festgeschrieben.** `STUFE_VOLUMEN = 1` zeigte auf
     die Projektion. Mit dem Filter dazwischen wäre das Volumen **vor** dem
     Filter gebildet worden -- der Optimierer hätte Material mitgezählt, das
     der Drucker nicht ablegen kann. Genau der stille Fehler, den das Konzept
     unter "typische Fehler" auffuehrt. Die Stufe wird jetzt aus der Kette
     abgeleitet.
   * **Die gedruckte Dichte geht über 1 hinaus**, um die bekannten
     `sqrt(eps)/2 = 0,005`. Der FE-Operator wies das zurueck. Abschneiden
     wäre falsch gewesen: Ein volles Element kommt mit 1,0044 heraus, auf 1
     gekappt wäre seine Ableitung null und der Optimierer könnte gerade die
     vollen Elemente nie mehr veraendern. Es gibt jetzt einen bezifferten
     Spielraum, und Wert und Ableitung bleiben zueinander konsistent.
   * **Die Druckrichtung bricht die Symmetrie, auch bei isotropem Werkstoff.**
     Der Abnahmetest "isotrop gibt in y und z dieselbe Steifigkeit" konnte mit
     dem Filter nicht mehr bestehen -- rund 0,05 Prozent Unterschied, weil die
     unterste Schicht unverändert durchgeht. Er prueft jetzt ohne die
     Fertigungsstufe, und ein zweiter Test haelt die gebrochene Symmetrie
     ausdrücklich fest.

   Ausserdem brauchen zwei M4-Tests jetzt mehr Iterationen: Der Filter nimmt
   Material weg, der Optimierer muss nachlegen. Mit 25 Iterationen blieb die
   Masse 3,6 Prozent unter dem Ziel -- ein abgebrochener Lauf, kein verfehltes
   Ziel.

5. ~~Fortsetzung auf xi_0~~ -- **gemessen, wird nicht gebaut** (10.10.2026).
   Der Dichteanstieg tritt bei 50 Schichten auf (62,3 Prozent steigende
   Graupaare ohne Brückenterm, Zwischendichte 0,164 unten gegen 0,666 oben),
   kostet aber keine Druckbarkeit: Beim Nachfiltern wechselt **kein** Element
   die Entscheidungsschwelle, in keinem der beiden Faelle. Was er kostet, ist
   Grauanteil, und den misst Mnd schon. Einschraenkung: gemessen ist ein Fall
   bei 50 Schichten; wer deutlich feiner rechnet, lässt
   `spikes/dichteanstieg_folgen.py` zuerst nochmal laufen
6. ~~MBB-Vergleich N/E/S/W~~ -- **gerechnet und im Wesentlichen bestanden**
   (12.10.2026). Der erste Anlauf ging bei E und W um 61 und 89 Punkte
   daneben; Ursache war die Eichung von Q auf fuenf Stützen in der ein
   Element dicken Scheibe, wirksam sind dort drei. Mit der Eichung auf drei:
   E 99,8 gegen 101,0 Prozent und W 100,1 gegen 100,0 -- also auf 1,2 und
   0,1 Punkte. Das **Laengenpaar E/W ist abgenommen**, und es ist das
   aussagekraeftige, weil die beiden sich nur im Ende unterscheiden, das am
   Bett liegt. N und S liegen im Niveau richtig (103,8 und 108,8 gegen 106,0
   und 111,0), aber welche teurer ist, ist vertauscht; kreuzweise waeren
   beide Abweichungen genau -2,2 Punkte. Das sieht nach einer Konvention aus
   und wird **nicht** behauptet -- klaeren würde es die Abbildung zu seinem
   Abschnitt 3.4.1, und die 2D-Arbeit ist nicht frei zugaenglich. Siehe
   `befunde.md`, "MBB-Vergleich, zweiter Anlauf"
7. ~~Bewegungsgrenze und Mindestdurchmesser mit Filter neu messen~~ --
   **gemessen 13.10.2026**. Die Bewegungsgrenze 0,2 trägt mit dem Filter
   in der Kette (kein Pendeln); bei 0,4 pendelt der Lauf, der Rand liegt
   also knapp darüber, und 0,1 ist 1,4 Prozent besser. Der Filter bricht
   die Laengenskala **nicht**: mit und ohne ergibt sich dieselbe
   gemessene Mindestgröße. Am echten Abnahmeteil ist die Vorgabe in der
   Lage "flach" eingehalten (6,571 gegen 6,0 mm). Siehe `befunde.md`,
   "Die zwei Nachmessungen von M5"

### Kommandozeilenbefehl -- **gebaut** (13.10.2026), zwischen M5 und M6

Kein Meilenstein des Konzepts, sondern ein Zwischenschritt auf Wunsch des
Nutzers: Er soll seine eigenen Teile rechnen können, bevor die GUI (M8)
kommt. Der Anlass ist gemessen und nicht erfunden -- der Abnahmefall mit
echter CAD-Geometrie hat vier Fehler gefunden, die 800 Einheitentests nicht
gefunden hatten. Alle vier lagen **zwischen** gepruefen Bausteinen. Wer selbst
rechnen kann, findet mehr davon; das ist der ganze Zweck.

`src/strukturoptimierer/cli.py`, zwei Unterbefehle:

```
python -m strukturoptimierer pruefe lauf.yaml
python -m strukturoptimierer rechne lauf.yaml
```

`pruefe` liest die Konfiguration und baut die Aufgabe, **ohne** zu rechnen.
Am Testteil sind das Sekunden gegen eine halbe Stunde, und es faengt
Tippfehler, bevor sie Rechenzeit kosten. Die Lage wird dabei **vor** dem Laden
der CAD-Datei geprueft -- `baue_aufgabe` prueft denselben Namen auch, aber
erst danach, und das Laden samt Vernetzen kostet bei einem echten Bauteil eine
Minute.

Drei Entscheidungen, die ich getroffen habe:

* **Der Verlauf wird waehrend des Laufs geschrieben, nicht danach.** Die
  Schleife kann `verlauf.jsonl` selbst fuehren; bricht ein langer Lauf ab, ist
  er dann trotzdem da. Eine Zeile je Iteration geht zugleich auf die Konsole
  (`--still` schaltet sie ab) -- ein halbstuendiger Lauf ohne Lebenszeichen
  lässt den Nutzer raten, ob das Programm rechnet oder hängt.
* **Gemessen wird am fertigen Netz, nicht am Voxelfeld.** Das Netz ist, was
  der Nutzer druckt, und alles andere im Bericht (Netzbefund, Brueckenpruefung)
  steht ohnehin am Netz.
* **Kein Ersatzwert, wenn eine Messung nicht geht.** Laesst sich der kleinste
  Durchmesser nicht messen, bleibt die Zeile im Bericht leer und der Grund
  steht als Warnung darin. Eine erfundene Zahl wäre schlimmer als keine.

**Dieser Stand rechnet keinen Festigkeitsnachweis.** Der Bericht weist den
Abschnitt als offen aus -- und der Befehl sagt es zusaetzlich am Ende jedes
Laufs auf der Konsole. Wer den Bericht nicht öffnet, muss es trotzdem
erfahren: Ein Ergebnis, das steif ist und die Zielmasse trifft, sieht fertig
aus und ist es nicht.

Ein Fehler, den ich beim Bauen gemacht habe, ist es wert, hier zu stehen: Ich
habe dem Bericht die **falsche Messung** übergeben. `duenne_stellen` meint
`DuenneStelle` aus `finde_duenne_stellen` (morphologische Öffnung am Netz),
ich habe `Merkmal` aus der Voxelmessung übergeben. Es lief fehlerfrei, weil
beide Typen `schicht`, `ort_mm` und `flaeche_mm2` heissen -- und es war
trotzdem die andere Größe: Die Voxelmessung gibt die Größe eines Merkmals,
die Netzmessung findet eine dünne Stelle **an** einem dicken Körper. Genau
so sehen Optimierungsergebnisse aus. Gefunden habe ich es nicht durch einen
Test, sondern beim Nachlesen, was der Bericht in dieser Zeile behauptet
("über die morphologische Öffnung gefunden"). Lehre: Gleiche Feldnamen sind
kein Beleg für dieselbe Bedeutung, und ein Durchlauf ohne Ausnahme ist kein
Beleg dafür, dass das Richtige gerechnet wurde.

19 Tests, darunter einer, der den Befehl als eigenen Prozess über
`python -m` aufruft -- alle anderen rufen `haupt` direkt und würden einen
Fehler in `__main__.py` oder im Rückgabewert nicht bemerken.

Vorgemerkt, nicht gebaut: ein Unterbefehl `fortsetze`. Die Schleife kann
Checkpoints schreiben und lesen, aber der MMA-Zustand fehlt darin (steht schon
in den Verbesserungen). Einen Checkpoint zu schreiben, ohne fortsetzen zu
können, wäre eine halbe Sache.

### Erster Lauf am echten Teil -- Fehler 57 und 58 (13.10.2026)

Der Befehl hat beim ersten vollstaendigen Lauf am Testteil (24,6 min,
`c = 6,4467`, Masse 0,01 Prozent unter dem Ziel) getan, wozu es ihn gibt: Er
hat zwei Fehler in einer Messung aufgedeckt, die seit M3 im Programm steht.
Beide sind behoben, Einzelheiten in `befunde.md`, "Der erste Lauf mit dem
neuen Befehl".

**Fehler 57: Die Öffnung rechnete mit spitzen Ecken keine Erosion.** Mit
`join_style="mitre"` entfernte sie Punkte, die weiter vom Rand weg waren als
der Erosionshalbmesser -- am Testteil 3,219 mm bei einem Halbmesser von
2,997 mm. Runde Ecken sind nicht eine Einstellung, sondern die Definition: An
einer einspringenden Ecke ist der Rand der Erosion ein Kreisbogen. Gegen
geschlossene Lösungen trifft `round` auf 0,04 Prozent, `mitre` unterdrueckt
den richtigen Eckenrest ganz.

**Fehler 58: Die gemeldete Anzahl war eine Eigenschaft der Abtastung.** 932
Meldungen bei 0,2 mm Schichthöhe, 177 bei 1,0 mm, 85 bei 2,0 mm -- dieselbe
Geometrie. Der Bericht nennt jetzt den **Flaechenanteil** zuerst; der ist
gemessen stabil (7,07 / 7,06 / 7,03 / 6,92 Prozent).

Dazu zwei Dinge, die keine Fehler im Code waren, aber Fehler in der
Darstellung:

* Der Bericht stellte "kleinster Durchmesser 1,727 mm" neben "gefordert
  6,000 mm". Beides richtig, zusammen irrefuehrend: 169 der 178 Merkmale
  hielten die Vorgabe ein, der Median lag bei 22,758 mm, und die beiden
  kleinsten Werte stammen aus den obersten Schichten, wo die geglaettete
  Isofläche auslaeuft. Der Abschnitt nennt jetzt Median, Anzahl und "N von M
  unter der Vorgabe".
* **Mein eigener Vorschlag war der schlechtere.** Ich hatte dem Nutzer den
  Rasterweg mit der Distanztransformation empfohlen und den runden Eckenstil
  als "nur die kleinste Änderung" dargestellt. Beim Nachrechnen ist der runde
  Eckenstil **exakt** -- der Rasterweg hätte ein exaktes Verfahren durch ein
  genaehertes ersetzt. Dem Nutzer gemeldet, gebaut ist der exakte Weg.

### Zwei Pruefungen vor dem Lauf (13.10.2026)

Angestossen von der Frage des Nutzers, ob die Voxelgröße nicht mindestens so
klein sein muss wie die Schichthöhe. Antwort: nein -- und die Frage hat eine
fehlende Prüfung in der **anderen** Richtung aufgedeckt. Die Schichthöhe
kommt in der Optimierung überhaupt nicht vor; sie begrenzt die Voxelgröße
nach unten (eine Voxelschicht dünner als eine Druckschicht kann der Drucker
nicht erzeugen), nicht nach oben. Beides steht jetzt als Warnung mit
Begruendung da.

Dazu die zweite, laengst vorgemerkte Prüfung: `unerreichbare_elemente` sagt
vor dem Lauf, ob eine geschützte Zone in der gewaehlten Lage schwebt. Am
Testteil in "hochkant" sind das zwoelf Elemente, und es sind die einzigen des
ganzen Bauteils, die nie gestützt werden können.

Beim Messen dafür ist eine **falsche Angabe in meiner eigenen Notiz**
aufgefallen: Sie nannte das obere Schraubenloch, dessen Wandung gemessen gar
nicht schwebt (0 von 240). Richtig ist das grosse Loch. Einzelheiten und die
Unterscheidung der beiden Faelle in `befunde.md`, "Zwei Pruefungen, die vor dem
Lauf greifen".

### Fortsetzen, bitgenau (13.10.2026)

Vor M6 gebaut, weil M6 die Zahl der Gleichungsloesungen je Iteration
verdoppelt: Aus dem halbstuendigen Lauf am Testteil werden dann rund drei
Viertel, und ein Lauf, den man nicht fortsetzen kann, kostet bei jedem
Abbruch alles.

* **`Optimierer.zustand()` und `.zustand_setzen()`** kapseln, was sich ein
  Optimierer merkt. OC merkt sich nichts, MMA drei Felder. Vorher griff
  niemand auf pyMOTOs Interna zu, und so bleibt es.
* **Der Checkpoint trägt Zustand und Kennung.** `lies_checkpoint` gibt
  jetzt einen benannten Verbund `Checkpoint` zurueck und kein Tupel mehr --
  mit M6 kommt der Zustand der Festigkeitsbedingung dazu, und ein Aufrufer,
  der `.x` schreibt, bricht daran nicht.
* **Unterbefehl `fortsetze`**, der die Kennung prueft und bei Abweichung
  abbricht, statt still weiterzurechnen.
* **`Ergebnis` trägt `bezug` und `optimiererzustand`.** Damit lässt sich
  ein Lauf ohne Datei fortsetzen -- was M6 für den Warmstart der
  Neuberechnung braucht.

Zwei Dinge, die dabei herauskamen: `offset` als das fehlende Zustandsfeld
(die Notiz nannte es nicht) und die Erkenntnis, dass ein Checkpoint
zahlenmaessig auch auf die falsche Bauteillage passt. Einzelheiten in
`befunde.md`, "Bitgenaues Fortsetzen: `offset` war das fehlende Feld".

### Das Abbruchkriterium greift jetzt (13.10.2026)

Der zweite der beiden Vorlaeufe vor M6. Seit M2 stand `max|dx| <= 1e-3` in der
Schleife, und seit M2 war es unerreichbar: Jeder Lauf fuhr die vollen 150
Iterationen, `abbruchgrund` sagte immer "iterationsgrenze".

Umgestellt auf **dieselbe Größe mit einem robusten Mass** -- die Wurzel aus
dem Mittel der Quadrate von `|dx|`, Schwelle 5e-3. Das Konzept nennt die
Größe ("Änderung der Entwurfsvariablen") mit Belegstufe [A] und dem Auftrag
an M2, sie abzustimmen; das Mass nennt es nicht. Es ist also keine Abweichung,
sondern die Abstimmung, die vorgesehen war -- derselbe Weg, auf dem `beta_ende`
von 8 auf 16 ging.

Nebenbei ist die Regel aus der Schleife in `darf_abbrechen` gewandert und
damit erstmals pruefbar: sechs Tests, darunter der entscheidende, dass ein
Maximum in Hoehe der Bewegungsgrenze den Abbruch nicht mehr aufhaelt.

Offen und vorgemerkt: Die Schwelle liegt im Bereich der eigenen Schwankung von
`rms` (0,004 bis 0,005 am Laufende). Die gesparten 12 bis 21 Iterationen sind
deshalb keine Zusage. Verlaesslich wäre die Bedingung über mehrere
Iterationen -- ungemessen.

### M6 Festigkeit -- erste Hälfte (14.10.2026)

Drei Bausteine, Tests zuerst, jeder für sich pruefbar.

**Spannungen und Versagensindex.** Die B-Matrix am Elementmittelpunkt (das
Konzept bewertet dort, und der Mittelpunkt ist keiner der acht Gauss-Punkte),
`sigma_e = rho^q C_0 B u_e` mit `q = 0,5`, und der Index aus fuenf Moden.
Pflichttest erfuellt: einachsiger Zug in sieben Winkeln gegen die
Handrechnung, und zwar scharf, weil die **führende Mode mit dem Winkel
wechselt** (0 Grad Querzug, 45 Grad Schub, 90 Grad Zug in der Ebene).

Zwei Entscheidungen zur Sauberkeit: Die B-Matrix im Mittelpunkt wird gegen das
**Mittel der acht Gauss-Matrizen** geprueft (hergeleitet, nicht abgelesen --
die gemischten Glieder heben sich über die symmetrischen Punkte weg), und die
Spannungsrechnung nimmt den **Operator** statt des Gitters, weil die Zuordnung
der 24 Freiheitsgrade aus pyMOTO kommt und eine Nachbildung eine zweite
Wahrheit wäre.

**Prüfung am binarisierten Ergebnis.** Fuehrt die Auswertevorschrift aus M3
mit dem neuen Index zusammen. Drei Materialwerte, und zwar als drei
**Rechnungen**: Die Streuung betrifft Zt, S und G13, und G13 ist ein
Steifigkeitswert -- ein anderes G13 ergibt ein anderes Verschiebungsfeld. Wer
nur die Festigkeiten tauscht, bekommt als Unterschied genau deren Verhältnis.
Ein Test lässt **nur** G13 streuen und verlangt, dass sich die Stufen
unterscheiden.

Ausgenommen wird zweierlei, aus zwei Gruenden: die Lasteinleitungszone (die
Spannung dort ist ein Ergebnis der Modellannahme) und die geschützten Zonen
(sie sind eine Vorgabe). Berichtet wird ihr Index trotzdem. Damit ist der
Pflichttest erfuellt, dass beide keine Neuberechnung ausloesen.

**Bericht und Befehl.** Der Abschnitt Festigkeit trägt Urteil, Auslastung als
Bereich, Ort, Lastfall und führende Mode im Klartext. Dazu der Satz, auf den
es zu diesem Zeitpunkt ankam: **"Die Festigkeitsbedingung war nicht Teil der
Optimierung."** Ein Bericht, der "haelt" sagt, liest sich sonst wie ein
Ergebnis, auf das hin optimiert wurde -- er sagte aber nur, ob es ohne Zutun
haelt. **Seit dem Abschluss von M6 steht dieser Satz nur noch dann da, wenn
wirklich ohne Bedingung gerechnet wurde**; mit Bedingung tritt der Hinweis an
seine Stelle, dass die Prüfung der Nachweis ist und eine vorgeschlagene
Reduktion ein Vorschlag bleibt. Ein Test bewacht beide Faelle.

Beim Testen gelernt und als Kommentar festgehalten: Die Lasteinleitungszone
frisst von **jeder** Seite drei Elementlagen (die getroffene plus zwei
Nachbarlagen). Bei sieben Lagen Hoehe bleibt genau eine zum Bewerten uebrig.

**Am echten Teil gerechnet, und von Hand nachgeprueft.** Auslastung 0,024 --
rund vierzigfache Reserve. Die Biegeformel am vollen Quader (25 x 75 mm,
150 mm Hebel, 100 N) gibt 0,0256; gemessen wurde 0,0240 am Bauteil mit
halbiertem Material, Verhältnis 0,94. Das bestätigt die ganze Kette gegen
eine Lehrbuchrechnung. Die Prüfung kostet 4,4 Iterationen, also 3,1 Prozent
eines Laufs.

Daraus eine Auskunft für den Nutzer, die vorher fehlte: Bei 50 Prozent
Gewichtsreduktion ist die Festigkeit weit von der Grenze entfernt.

Damals offen und seither erledigt: die Bedingung in der Schleife (geglaettete
Moden, P-Norm mit adaptiver Normierung, adjungierte Lösung, MMA mit zwei
Bedingungen) und die Neuberechnung mit `V_neu` und Warmstart -- siehe den
Abschnitt darunter.

### M6 Festigkeit -- **abgeschlossen** (15.10.2026)

Alle fuenf Schritte gerechnet und verdrahtet, Durchsicht nach dem Verfahren
aus `CLAUDE.md` gelaufen. Einzelheiten der Messungen in `befunde.md` ("Die
Festigkeitsbedingung in der Schleife" und der Nachtrag dazu), Einzelheiten der
Durchsicht in `befunde.md`, "Durchsicht nach M6".

**Was gemessen ist.** Auf einer bemassten Aufgabe (62 x 31 x 6 bei h = 0,5 mm,
11 532 Elemente, R_xy/Hoehe = 16,5 Prozent) senkt die Bedingung den
Nachweisindex von 1,036 auf 0,966 -- von "haelt nicht" auf "haelt" -- und
kostet 2,4 Prozent Steifigkeit. Ist sie beim bestellten Volumen unerfuellbar,
**zerstoert** sie den Entwurf: Index 14,655 und 21,140 gegen 1,224 und 1,507
ohne sie, und das bei einer Aufgabe, die lösbar ist (voll gefüllt 0,941).
Deshalb erkennt `optimize/ablauf.py` einen solchen Lauf an `G` und verwirft
ihn. Die Volumen-Nachrechnung wurde an drei Faellen von Hand nachgesehen: bei
80 N wird das Bestellte angenommen und zu `G` gewarnt, bei 99 N findet **eine**
Nachrechnung 59,7 statt 60 Prozent, bei 120 N schlaegt die Vorabpruefung am
vollen Entwurfsraum sofort an.

**Was angenommen bleibt** (jedes einzeln vorgemerkt): das Iterationsbudget
eines Warmstarts (voreingestellt das volle, bewusst grosszuegig), der Warmstart
aus einem verworfenen Entwurf, und dass die Einschachtelung in einem
vollstaendigen Lauf greift -- belegt ist sie mit dem gemessenen `r` als
Stellvertreter, nicht am ganzen Lauf. Die Schranke von einem Prozent für `G`
stützt sich auf zwei Messwerte (1,001 und 1,002). `P = 8`, `q = 0,5`,
`eps = 1e-3` und `alpha = 0,5` stehen so im Konzept und sind nicht eigens
nachgemessen. Das Konzept nennt die Nachrechnung selbst "Heuristik ohne
Konvergenzgarantie".

**Welche frueheren Befunde nicht mehr unbesehen gelten.** "150 Iterationen
genuegen" und die Abbruchschwelle `rms|dx| <= 5e-3` sind **ohne**
Festigkeitsbedingung gemessen; mit zwei Bedingungen geht MMA einen anderen Weg.
Ein einzelner Datenpunkt spricht dafür, dass es weiter trägt: Ein
beschraenkter Lauf auf der bemassten Aufgabe brach nach 128 von 150 Iterationen
als konvergiert ab. Dasselbe gilt für `beta_ende = 16`. Und die Abnahmen von
M2 und M4 beschreiben weiter den Lauf **ohne** Bedingung -- das ist die
Voreinstellung von `fuehre_lauf_aus` --, aber nicht mehr, was die
Kommandozeile tut.

### M7 Druckausrichtung -- **abgeschlossen** (18.10.2026)

Die Kurzrechnung wählt unter den vom Nutzer genannten Druckrichtungen,
`manufacturing/orientation.py`, auf der Kommandozeile der Befehl
`ausrichtung`. Alle vier Pflichttests bestehen, die Abnahme an drei Teilen
ebenfalls. **Das 10-Prozent-Band ist gestrichen** -- dazu unten.
Durchsicht nach dem Verfahren aus CLAUDE.md gelaufen; Einzelheiten in
`befunde.md`, "Durchsicht nach M7". Sie hat vier ueberholte Stellen und
einen Fehler gefunden, den kein Test hatte: Die Kurzrechnung verwarf **jede**
Warnung des Aufbaus, weil eine davon erwartet ist.

**Was gemessen ist.** Die Abnahme traf dreimal von dreimal die richtige
Ausrichtung, und die Gegenprobe mit Festigkeitsbedingung dreht die Rangfolge
nicht (0,2094 gegen 0,3854 statt 0,2127 gegen 0,3858). Der Zugstab-Pflichttest
zeigt Faktor 86 zwischen Last in der Schichtebene und quer dazu. Einzelheiten
in `befunde.md`, "Die Abnahme von M7".

**Der Vorbehalt, der schwerer wiegt als die Trefferquote.** Die Kurzrechnung
trifft die **Reihenfolge** jedes Mal, den **Abstand** kein einziges Mal:

| Teil | Verhältnis Kurzrechnung | nach der Optimierung |
|---|---|---|
| kragarm_biegung | 2,40 | 1,81 |
| kragarm_zug | 9,45 | 1,76 |
| balken_quer | 3,44 | **1,004** |

Bei `balken_quer` meldet sie 244 Prozent Vorsprung; nach der Optimierung sind
es 0,39 Prozent. Der Optimierer arbeitet den Unterschied weg, den die
Kurzrechnung am vollen Block sieht -- genau das, was das Konzept als offenen
Punkt benannt hatte.

**Damit ist "M7 stimmt das Band ab" beantwortet, und zwar negativ.** Das Band
sollte erkennen, wann die Festigkeit nicht entscheidet und der Stützbedarf
uebernehmen muss. Genau dieser Fall lag vor, und das Band hat ihn nicht
erkannt. Es misst eine Größe, die nicht in die entscheidende uebersetzt.

**Entscheidung des Nutzers (18.10.2026): Das Band ist gestrichen.** Die
Kurzrechnung ordnet weiter nach dem Zwischenschicht-Index -- diese Ordnung
hat sich als zuverlaessig erwiesen -- und weist Stützbedarf und Bettflaeche
**daneben** aus, statt sie über eine Schwelle einzurechnen. Die Ausgabe
sagt dazu, dass der Abstand nicht in den Abstand nach der Optimierung
uebersetzt, mit den gemessenen Zahlen. Bei exakt gleichem Index entscheiden
Stützbedarf und Bettflaeche weiterhin -- das ist keine Schwelle, sondern
Bestimmtheit, damit nicht die Reihenfolge im Verzeichnis den Ausschlag gibt.

Das ist eine **Abweichung vom Konzept**, die dort als Moeglichkeit angelegt
war: "Das Band von 10 % ist eine Annahme, M7 stimmt es ab." Abgestimmt ist es
jetzt -- auf null.

**Zwei Befunde über die Methode**, beide in `befunde.md`:

* Die Lasteinleitungszone zählt Elementlagen, nicht Millimeter. Beim
  Vergroebern auf die doppelte Voxelkante verdoppelt sich ihre physikalische
  Reichweite; an einem 24 x 12 x 6 mm Quader bleibt dann **kein** Element zu
  bewerten.
* Für einen **Vergleich** zweier Ausrichtungen muss das Teil in beiden
  bemasst sein, also mindestens rund 30 Voxel in **allen drei** Richtungen.
  Gerade bei flachen Teilen, wo die Ausrichtungsfrage am interessantesten
  ist, ist eine der Lagen nicht sauber zu rechnen.

### Planer -- **gebaut** (18.10.2026), Vorbedingung für M8

Das Konzept verlangt ihn unter "Regeln für die Numerik": "Vor jedem Lauf
schaetzt ein Planer Elementzahl, Freiheitsgrade, Speicher und Zeit." Gebaut
war davon nichts, und der Voxelschieber aus M8 hängt daran -- er soll die
geschätzte Rechenzeit anzeigen.

`optimize/planer.py` trennt, was das Konzept trennt. Elementzahl, Knoten,
Freiheitsgrade und die Nichtnullen der Matrix sind **ausgerechnet**: für die
Matrix gibt es die geschlossene Formel `9 * Produkt(3 * (n_d + 1) - 2)`,
geprueft gegen die wirklich zusammengebaute Matrix bei fuenf Gitterformen.
Zeit und Speicher sind **gemessen**; der Speicher wird dabei gezählt (die
Felder, die der Loeser haelt) statt am Prozess gemessen, weil die gezählte
Zahl wiederholbar ist.

**Der Befund, der die Bauart geändert hat:** Der Anlauf eines Laufs ist
billiger als der Lauf. Gemessen am Kragarm mit 9.920 Elementen
(`spikes/planer_abweichung.py`): die ersten vier Iterationen 1,225 s, der
Median über alle 137 gefahrenen 1,638 s -- **34 Prozent mehr**. Grund ist,
was das Konzept selbst nennt: Hohlräume verschlechtern die Kondition, und
sie entstehen erst im Lauf.

Daraus folgte zweierlei. Die Schaetzung trägt eine Warnung mit der
gemessenen Größenordnung und sagt, dass sie eine untere Schranke ist --
**verrechnet** wird der Faktor nicht, eine Messung an einer Aufgabe ist kein
Gesetz. Und die Kommandozeile rechnet gar nicht mehr vorab: Sie nimmt die
Zeiten, die die Schleife ohnehin protokolliert, und führt die Hochrechnung
alle 25 Iterationen nach. Damit wird sie von selbst richtig, und der Lauf
zahlt nichts dafür -- ein eigener Kalibrierlauf hätte rund drei Prozent
Rechenzeit gekostet.

Die Prüfansicht (`pruefe`) nennt jetzt die Größe des Gleichungssystems. Am
Beispielteil: 154.146 freie Freiheitsgrade, 11.772.090 Matrixeinträge,
134,7 MB allein für die Matrix.

Nebenbei fällt eine alte Entscheidung in Zahlen: Spike A hatte den AMG
gewaehlt, weil der direkte Loeser bei 16.000 Elementen 45 s und 2 GB
brauchte. Jetzt lässt sich das an jeder Größe nachrechnen, und ein Test
haelt fest, dass die AMG-Hierarchie schon bei 6 x 5 x 5 Elementen unter der
Füllung von L und U liegt.

Einzelheiten in `befunde.md`, "Der Planer, und warum der Anlauf eines Laufs
luegt".

### M8 Oberfläche -- **im Kern gebaut** (19.10.2026); Durchsicht am 22.11.2026 gelaufen, nur die Abnahme steht aus (Entscheidung des Nutzers)

Gebaut ist der Weg, den ein Nutzer geht: Konfiguration oeffnen, Bauteil
sehen, Schieber stellen, markieren, prüfen, rechnen, Ergebnis ansehen.

| Teil | Stand |
|---|---|
| Eingabelogik (Massen, Voxelgrenze), qt-frei | fertig |
| Druckerprofile und die Listen der Auswahlmenues | fertig |
| Prüfansicht, liegt als `pruefansicht.html` beim Ergebnis | fertig |
| Konfigurationsdatei schreiben (Hin und Zurueck geprueft) | fertig |
| Fenster: Dialog, Modellansicht, aufklappbare Bereiche | fertig |
| Lager, Kräfte, geschützte Bereiche in der Ansicht | fertig |
| Rechnen aus dem Fenster, eigener Faden, Protokoll, Fortschritt | fertig |
| Kennzahlen vorher und nachher | fertig |
| Ergebnisnetz in der Ansicht | fertig |
| Markieren durch Anklicken (Lager, Kraft, Bettflaeche) | fertig |
| Markieren durch Anklicken (geschützter Bereich) | fertig 19.10.2026 |
| Bauteillage im Fenster wählbar | fertig 19.10.2026 |
| Materialwerte im Fenster überschreibbar | fertig 19.10.2026 |
| STL-Export als Menüeintrag | fertig 19.10.2026 |
| Auslastung vorher und nachher | fertig 19.10.2026 |

**Die Durchsicht hat fuenf Luecken gegen das Konzept gefunden** -- keine
davon hätte ein Test gezeigt, weil Tests prüfen, was man sich vorgestellt
hat. **Alle fuenf sind am 19.10.2026 geschlossen**; Einzelheiten in
`befunde.md`, "Durchsicht nach M8":

1. ~~Der Sicherheitsfaktor ist nicht aenderbar.~~ **Erledigt:** Er geht
   jetzt über einen Knopf in die **Profildatei** -- Das Konzept verlangt es
   ausdrücklich ("deren Werte sich ueberschreiben lassen (beim Material
   auch der Sicherheitsfaktor)"). Im Fenster steht er auf "nur lesen" --
   und das aus einem Grund, der tiefer liegt: **Die Konfigurationsdatei hat
   keinen Platz dafür.** `material:` ist ein blosser Profilname, und
   `experte:` ist laut Konzept für Filterradius, p, beta, Iterationen,
   Bewegungsgrenze und Loeser gedacht. Eine Änderung wäre also eine
   Änderung am Dateiformat -- vorzuschlagen, nicht zu entscheiden.
2. ~~Unter dem Voxelschieber steht keine Rechenzeit.~~ **Erledigt** mit
   dem Knopf 'Kalibrieren'. Urspruenglich: Das Konzept nennt
   sie ausdrücklich ("darunter die geschätzte Rechenzeit aus dem
   Kalibrierlauf des Planers"). Der Planer kann es (`planer.plane`), wird
   aber vom Programm **nirgends gerufen** -- gebaut und ungenutzt. Fehlt
   ein Knopf "Kalibrieren", der an zwei bis drei Voxelgrößen misst;
   danach könnte der Schieber die Zeit für jede Stellung zeigen.
3. ~~Die Zielmasse lässt sich nur in Gramm eingeben.~~ **Erledigt.** Das Konzept nennt
   "Gramm oder Kilogramm".
4. ~~Es fehlen die Knoepfe "Schliessen" und "Hilfe".~~ **Erledigt.** Das Konzept nennt
   sie beim Vorbild ausdrücklich; Schliessen gibt es nur im Menue.

5. ~~Die Prüfansicht hat keinen Werkstoffabschnitt.~~ **Erledigt** --
   Sicherheitsfaktor, Kennwerte, Datenqualität und Probenprofil stehen
   jetzt darin, und der Bericht nennt sie ebenfalls.

Dazu aus dem Betrieb: Ein Lauf aus dem Fenster heraus ist am Beispielteil
durchgelaufen (40 Iterationen), waehrend das Fenster ansprechbar blieb.

Seit dem 19.10.2026 sind auch die fünf Punkte erledigt, die eine
zweite Durchsicht gegen das Konzept gefunden hat -- Einzelheiten
unten unter "Die fünf Lücken von M8".

Die **Abnahme** von M8 steht noch aus -- das Konzept nennt für die
Oberfläche kein eigenes Abnahmekriterium, und was an ihre Stelle tritt,
ist zu klaeren.


### Richtiges Deutsch und eine Umschaltung auf Englisch (19.10.2026)

Zwei Wünsche des Nutzers, dem Programm von außen angesehen: Im
Nutzertext stand `ae oe ue ss` statt `ä ö ü ß`, und eine englische
Oberfläche gab es nicht.

**Die Umlaute** sind mit einem eigenen Werkzeug umgestellt
(`scripts/umlaute.py`) und nicht von Hand: 49 Dateien, 1519 Tests grün.
Umgestellt wurde **nur Nutzertext und Dokumentation** -- Kommentare,
Docstrings und Bezeichner bleiben, wie sie sind. Das war die Entscheidung
des Nutzers und sie ist die sicherere: Ein Bezeichner mit Umlaut ist in
Python erlaubt, aber jede Stelle, die ihn als Zeichenkette führt
(Konfigurationsfelder, YAML-Schlüssel), hängt daran. Drei eigene Fehler
dabei, alle in `befunde.md` -- der lehrreichste: `str.replace` auf dem
geparsten Wert traf auch Attributnamen in f-Strings (`festigkeit.hält`).
Seitdem wird **über Positionen gespleißt**, und ein Vergleich der
Syntaxbäume beweist, dass sich nur Zeichenketten geändert haben.

**Die Umschaltung** übersetzt **an der Anzeigegrenze** und nicht an den
784 Stellen, an denen Text entsteht: im HTML-Erzeuger des Berichts und
beim Beschriften der Bedienteile (`ui/sprache.py`, `ui/qt/uebersetzen.py`).
Der **deutsche Text ist der Schlüssel**; fehlt ein Eintrag, bleibt
Deutsch stehen. Das hält die Engine frei von Sprachfragen -- eine
Meldung aus der Rechnung bleibt, was sie ist.

| Teil | Stand |
|---|---|
| Katalog deutsch -> englisch, 191 Einträge | fertig |
| Oberfläche, in beide Richtungen, Wahl wird gemerkt | fertig |
| Bericht und Prüfansicht (Titel, Namen, Anmerkungen, Werte) | fertig |
| Meldungen der Engine | **bleiben deutsch**, so gewollt |

Beim Nachsehen der englischen Prüfansicht sind **zwei Dinge
aufgefallen**, die kein Test gezeigt hätte:

* Der Tausendertrenner blieb deutsch: `29.250` liest ein englischer
  Leser als neunundzwanzig. `zahl_als_text` fragt jetzt die Sprache.
* Die Wertspalte war von der Übersetzung ausgenommen -- mit der
  Begründung, "125,66 g" heiße in jeder Sprache dasselbe. In ihr stehen
  aber auch ganze Sätze ("nicht angegeben", "wird im Lauf gemessen"),
  und die blieben als einzige deutsch im englischen Bericht stehen. Jetzt
  geht auch sie durch den Katalog; Zahlen stehen dort nicht und bleiben
  unberührt.

**Dann habe ich das Fenster angesehen** (`spikes/m8_sprache_probe.py`
nimmt es in beiden Sprachen auf und sucht in der englischen Prüfansicht
nach deutschen Resten). Drei weitere Befunde, keiner davon durch einen
Test erreichbar:

* **Die Statuszeile und die Zeile unter dem Voxelschieber blieben
  deutsch.** Beide entstehen aus Zahlen und festen Stücken, stehen also
  in keinem Katalog. Sie werden jetzt beim Umschalten neu gebaut; die
  Zusammenfassung hat dafür eine eigene Methode bekommen.
* **Jede Warnung stand zweimal in der Prüfansicht.** Das Fenster
  übergibt `aufbau.warnungen`, und das **ist** `aufgabe.warnungen` --
  `pruefansicht` nahm beide auf. Wer zwei gleichlautende Zeilen liest,
  hält sie für zwei Befunde. Das war kein Fehler der Übersetzung,
  sondern einer, der mir nur auffiel, weil die deutschen Reste
  **doppelt** gezählt wurden.
* **Die Tests ließen das Programm auf Englisch zurück.** Das Fenster
  merkt sich die Sprache in der Ablage von Qt -- so gewollt. Ein Test,
  der umschaltete, ließ damit jedes später gebaute Fenster englisch
  starten, und wer die Suite laufen ließ, fand sein Programm danach auf
  Englisch. Eine Vorrichtung stellt den Wert jetzt zurück.

Offen bleibt: Sätze, in denen Zahlen stecken, haben keinen festen
Schlüssel. Die sechs sichtbaren aus der Prüfansicht sind zerlegt,
Statuszeile und Voxelzeile ebenso -- **die Warnungen des Aufbaus nicht**
("Vom geschützten Bereich 'x' liegen 20 von 260 Elementen außerhalb").
Sie tragen Namen und Zahlen aus der Konfiguration; dafür bräuchte es
Meldungen mit Platzhaltern, also einen Umbau an den Stellen, die sie
erzeugen. Das Laufprotokoll ist auch nicht übersetzt. Beides bleibt
deutsch, und der Umschalter sagt es.

### Die fünf Lücken von M8 (19.10.2026)

Auf die Frage, was bis zu einem vollständigen Test noch fehlt, bin ich
die Liste des Konzepts ("Oberfläche") Punkt für Punkt gegen den Code
gegangen. Fünf Dinge fehlten, alle sind jetzt gebaut.

| Lücke | Stand |
|---|---|
| Geschützte Bereiche nicht anklickbar | `ui/flaechen.py`, am Testteil gemessen |
| Materialwerte nicht überschreibbar | Maske über "Werte ändern ..." |
| Bauteillage im Fenster nicht wählbar | Auswahlmenü im Druckerbereich |
| Auslastung "vorher" fehlte | im Bericht, kostet eine Lösung |
| STL-Export nur als Nebenwirkung | Eintrag im Dateimenü |

**Die Bohrungswand war die eigentliche Arbeit.** Aus einem *Punkt*
folgt kein Zylinder -- aus der *Fläche* unter dem Punkt schon: vom
getroffenen Dreieck über die Nachbarn wachsen, solange der Knick klein
bleibt (die Kante zur Deckfläche hat 90 Grad und hält das Wachstum von
selbst auf), dann die Achse als kleinster Singulärvektor der Normalen
und ein Kreis quer dazu. Am Testteil trifft das die drei Bohrungen auf
**0,000 mm im Radius**, 0,000 mm in der Mitte und unter 0,1 Grad in der
Achse -- bei 8.486, 21.328 und 83.000 Dreiecken gleich gut. Die
Wandstärke kommt vom Nutzer; sie steht in keiner Geometrie.

**Drei Mängel sind nebenbei aufgefallen**, keiner davon durch einen
Test erreichbar:

* **Die Dichte stand in der falschen Einheit im Bericht.** `t/mm^3 *
  1e6` ist g/mm^3, nicht g/cm^3 -- PLA erschien mit 0,00124 statt 1,24.
  Keine Rechnung war betroffen, aber wer die Prüfansicht gegen ein
  Datenblatt hält, hätte dreimal nachgesehen. Aufgefallen beim Bau der
  Eingabemaske, weil dieselbe Umrechnung dort in beide Richtungen
  stimmen muss.
* **Das Material-Dropdown war nicht verdrahtet.** Ein Auswahlmenü, das
  nichts auswählt.
* **Der Materialordner wurde nur neben der Konfiguration gesucht**,
  während der Leser nach oben weitersucht -- im Beispielprojekt stand
  deshalb ein einziger Name darin.

**Und zwei eigene Fehler, beide von den eigenen Tests gefunden:**

1. Ich hatte als Test hingeschrieben, eine leere Zone müsse die
   Auslastung **erhöhen**. Gemessen: 1,231 voll gegen 1,181 mit leerer
   Zone, also weniger. Die leere Zone liegt an der Einspannung, wo die
   Spitze sitzt; mit dem Material verschwindet das Element, das die
   Spitze trug, aus der Bewertung. Die Zahl vergleicht sich **innerhalb
   einer Aufgabe**, nicht zwischen zweien.
2. Das getroffene Dreieck suchte ich zuerst über die **Dreiecksmitten**.
   Am Probezylinder lag die nächste Mitte 3,3 mm neben dem Treffer --
   Manteldreiecke sind so lang wie der Zylinder hoch ist. Neben einer
   Kante hätte das auf die falsche Fläche gezeigt. Jetzt wird der echte
   Abstand zur Fläche gerechnet.

**Gemessen, was die neue Kennzahl kostet**
(`spikes/kosten_auslastung_vorher.py`): Die Auslastung des vollen
Entwurfsraums kostet durchweg das 2,9-fache der Nachgiebigkeit, die der
Lauf ohnehin bezahlt -- 2,00 s bei 2.000, 7,78 s bei 16.000 und 26,88 s
bei 54.000 Elementen. Bei 150 Iterationen sind das rund 3 Prozent.
Vorher wurde sie nur gerechnet, wenn die Festigkeit nicht hielt.

**Offen bleibt die Abnahme von M8.** Das Konzept nennt für die
Oberfläche kein messbares Kriterium, anders als für M0 bis M7. Mein
Vorschlag an den Nutzer: zwei Teile vollständig durch das Fenster, jede
Eingabe nur dort erzeugt, beide Läufe bis zum Bericht. Entschieden ist
das nicht.

### Offset beim Markieren (19.10.2026)

Wunsch des Nutzers: Wer ein Lager oder eine Kraft festlegt, soll gleich
sagen können, wie viel Material darum herum stehen bleibt -- "sagen wir
man hat eine 4mm bohrung und markiert den zylinder und nimmt einen 1mm
offset dann wäre der zylinder für das nicht bearbeitungsraum ein
durchmesser mit 6mm. das selbe bei flächen, sie werden wie eine
symmetrische extrusion (im CAD) in beide Seiten oder eine".

Das Ergebnis ist ein ganz gewöhnlicher geschützter Bereich; neu ist,
dass er mit einem Klick entsteht statt mit zwei Einträgen in der Datei.

| Unter dem Klick | Auswahl | Zone bei Offset > 0 |
|---|---|---|
| Zylinderfläche | `zylinder` | `hohlzylinder`, außen = Radius + Offset |
| ebene Fläche | `ebene` | `quader`, die Fläche herausgezogen |
| nichts davon | `ebene` durch den Treffer | keine |

**Zwei Dinge sind dafür neu.**

*Die Auswahl an einer Bohrung ist jetzt der Zylinder.* Das Konzept sagt
es für die Oberfläche ausdrücklich ("Bohrungen erkennt das Programm
dann aus den Zylinderflächen der STEP-Datei und bietet sie zur
Markierung an"), und eine Ebene durch den Trefferpunkt hätte quer durch
das Loch geschnitten.

*Die Konfigurationsdatei kennt eine zweite Schreibweise für den
Quader:* `{mittelpunkt_mm, achsen, kanten_mm}` neben dem bisherigen
`{unten_mm, oben_mm}`. Das Auswahlobjekt `Quader` konnte eigene Achsen
von Anfang an ("Er ist bewusst **nicht** achsparallel festgelegt") --
nur die Datei kannte die Schreibweise nicht. Gebraucht wird sie, weil
eine angeklickte Fläche selten achsparallel steht: Eine um 30 Grad
gedrehte 20 x 8 mm große Fläche in eine achsparallele Kiste zu zwingen
macht sie 21,3 mm breit, und die geschützte Zone wäre größer als das,
worauf jemand geklickt hat. Ein Test hält genau das fest.

**Entschieden und nicht geraten:** Offset 0 heißt "keine Zone" -- es
gibt keinen stillen Vorgabewert. Bei einem geschützten Bereich, den der
Nutzer selbst anlegt, muss der Offset größer als null sein; eine Zone
ohne Dicke umschließt kein Element. Quer zur Fläche wächst nichts: Der
Offset zieht die Fläche heraus, er macht sie nicht größer.

Nebenbei: Die bis zu drei Dialoge je Klick (Name, Betrag, Wandstärke)
sind einer geworden. Vorher war beim Abbrechen des dritten die Eingabe
der ersten beiden weg.

### Lager und Kräfte als Liste (19.10.2026)

Wunsch des Nutzers: "man hat eine liste mit allen angelegten kräften
und lagern und kann dort die richtung und kräfte ändern sowie
löschen". Die Oberfläche konnte anlegen und nie zurücknehmen -- wer
einen Betrag korrigieren wollte, musste die Datei öffnen.

Die Tabelle hinter "Lager und Kräfte ..." zeigt Art, Name, Lastfall,
die drei Kraftkomponenten und die Auswahlgeometrie. Geändert wird
alles außer der Geometrie; dafür wird neu markiert.

**Damit sind zwei Lücken zu, die ich vorher selbst genannt hatte:**
der zweite Lastfall (die Spalte gibt es jetzt) und das Löschen.

**Was die Liste nicht zeigt, behält sie trotzdem.** Eine Kraft trägt
ein Moment und eine Verteilung (`gleichmaessig` oder
`bolzenpressung`); beides hat keine Spalte. Still auf null zu setzen,
was keine Spalte hat, wäre der schlimmste Fall -- die Zeilen wandeln
deshalb den ursprünglichen Eintrag ab, statt einen neuen zu bauen. Ein
Test hält genau das fest.

**Geprüft wird in der Oberfläche, nicht erst beim Schreiben:** leere
und doppelte Namen, Lastfall unter 1, Lücken in der Nummerierung (das
Konzept verlangt "fortlaufend ab 1", und der Leser lehnt eine Lücke
ab), und eine Kraft, die auf null gestellt wurde. Eine Oberfläche, die
eine Datei schreibt, die das eigene Programm nicht mehr öffnet, wäre
die unangenehmste Art, eine Eingabe abzulehnen.

**Vorgemerktes kommt beim Öffnen der Liste in die Konfiguration.**
Sonst zeigte sie nicht, was gerade angeklickt wurde, und ein Löschen
darin hätte die Markierung nicht erreicht. Geschrieben wird dadurch
nichts -- die Datei entsteht erst beim Generieren.

Beim Ansehen fiel die Breite auf: Drei Drehfelder melden je 154 Punkte
Platzbedarf und drängten die Spalte "Auswahl" aus dem Fenster -- und
gerade sie sagt, welches Loch gemeint ist.

### Werkstoffe aus Datenblättern (20.10.2026)

Der Nutzer hat vierzehn technische Datenblätter in einer Tabelle
zusammengetragen -- nach seinen Worten die mit den meisten Angaben, die
zu bekommen waren -- und gefragt: "Welche Möglichkeiten haben wir da?
Einen generischen Wert für jedes Material anlegen ... oder kann man die
Werte aus den anderen Werten berechnen?"

**Berechnen geht nicht, und das ist keine Bequemlichkeit.** Ein
transversal isotroper Werkstoff hat fünf unabhängige
Steifigkeitskonstanten: E1, E3, nu12, nu13, G13. G13 steckt in keiner
Kombination der anderen vier; `G = E/(2(1+nu))` gilt nur isotrop.
Druck- und Schubfestigkeit sind ebenso eigene Größen. Auch die
Biegewerte der Tabelle geben nichts her: Bambu PLA Basic hat 76 MPa
Biegefestigkeit gegen 35 MPa Zugfestigkeit, und dieser Faktor zwei
kommt aus der Prüfmechanik (in der Biegung trägt die Randfaser, in der
Zugprobe der schwächste Querschnitt).

**Nachgeschlagen, und die Literatur hilft auch nicht weiter.**
Gedruckte Druckproben erreichen in Studien 22 bis 32 MPa bei ABS und
PLA -- teils **unter** der Zugfestigkeit derselben Werkstoffe, weil
gedruckte Proben unter Druck knicken statt zu fließen. Ein Paper
behandelt das Verhältnis Zwischenschichtschub zu Zugfestigkeit
ausdrücklich als Materialkonstante für die FE-Rechnung; die Zahlen
stehen im Volltext und gälten für fremde Druckeinstellungen.

**Also angesetzt statt geschätzt.** Kein Druckbonus (Xc = Xt,
Zc = Zt), Schub am unteren Rand (S = 0,6 · Zt), nu je Klasse, G13
isotrop mit der größten Streuung. Das Ergebnis wird eher zu schwer als
zu schwach. Die Verhältnisse hängen an den **gemessenen** Werten, nicht
an festen Zahlen je Klasse -- sonst wären ein PET-CF mit 65,9 MPa und
ein PLA Matte mit 20,9 MPa am Ende gleich stark.

13 der 14 Zeilen ergeben ein Profil. **Polymaker PolyLite PLA nennt
keinen Z-Modul** und wird übersprungen, mit Meldung: Still zu
überspringen wäre das Schlimmste -- der Nutzer zählt vierzehn Zeilen
und fände dreizehn Dateien.

Im Fenster gibt es die Klasse jetzt als Auswahl mit dem Knopf
"Fehlende ansetzen". Er schreibt die sechs Werte **in die Felder**,
nicht an ihnen vorbei: Ein Wert, der erst beim Rechnen entsteht, wäre
der stille Vorgabewert, den die Projektregeln verbieten. Das
Probenprofil bekommt den Herkunftssatz -- aber nur, wenn es leer ist;
was der Nutzer über seine Proben geschrieben hat, ist mehr wert.

**Offen:** Die Ansätze sind konservativ, nicht gemessen. Der einzige
Weg zu `datenqualitaet: 3` ist ein eigener Druck- und Scherversuch;
bis dahin steht in jedem Bericht, woher die Zahlen kommen.

### Materialmaske, Einstellungen und Kategorien (20.10.2026)

Vier Wünsche des Nutzers auf einmal, alle aus derselben Beobachtung:
"Da viele Filamenthersteller auch nur einen Wert pro Test angeben ..."

**1. Ein Wert je Prüfung.** Wer nur einen Zugmodul und eine
Zugfestigkeit hat, drückt "Z aus X-Y"; daraus werden E3 und Zt. **Die
Verhältnisse sind gemessen, nicht geschätzt** -- aus der Tabelle des
Nutzers selbst, in der 13 Filamente beide Richtungen nennen
(`spikes/anisotropie_aus_der_tabelle.py`):

| Klasse | n | E3/E1 (Median) | Zt/Xt (kleinster) | Zt/Xt (Median) |
|---|---|---|---|---|
| PLA | 6 | 0,888 | 0,486 | 0,685 |
| ABS | 2 | 0,909 | 0,848 | 0,869 |
| ASA | 2 | 0,846 | 0,731 | 0,784 |
| PETG | 2 | 0,867 | 0,390 | 0,538 |
| PET-CF | 1 | 0,651 | 0,423 | -- |

Beim Modul steht der Median (keine Sicherheitswirkung), bei der
Festigkeit der **kleinste** gemessene Wert.

**Wieder eine Annahme von mir, die die Daten nicht stützen:** Ich hatte
PET-CF als schlechtesten Fall erwartet -- Fasern liegen in der Bahn,
quer dazu trägt nur die Matrix. Beim Modul stimmt das (0,651). Bei der
Festigkeit liegt aber Polymaker PETG mit 0,390 darunter: Eine schwache
Schichthaftung schlägt die Faseranisotropie. Steht als Test da.

**2. Einheit und Erklärung an jedem Feld.** Alle 15 Felder tragen jetzt
einen Hinweis, der erscheint, wenn die Maus darüber steht, und eine
Einheit -- die dimensionslosen einen Strich, damit nicht offenbleibt,
ob die Einheit nur vergessen wurde. Zwei Tests halten das fest.

**3. Komma oder Punkt, als eigene Einstellung.** "1.234" heißt hier
tausendzweihundertvierunddreißig und im englischen Sprachraum eins
Komma zwei drei vier. Die Einstellung steht **nicht** an der Sprache:
Wer englische Datenblätter abtippt, will vielleicht trotzdem deutsche
Zahlen. Voreingestellt folgt sie der Sprache.

Dabei aufgeräumt: Dieselbe Regel lag **dreimal** im Code (Markierdialog,
Lastenliste, Planer), jedes Mal als `if sprache() == "de"`, und der
Bericht schrieb das Komma sogar fest. Jetzt entscheidet
`ui/zahlen.py` allein. Qt bekommt die Schreibweise über seine
Landessprache mit -- ohne das stünde im Drehfeld "0,50" und daneben
"0.50", also genau die Verwechslung, vor der die Einstellung schützen
soll.

Das Sprachmenü ist dabei verschwunden: Sprache und Trennzeichen stehen
zusammen im Dialog **Einstellungen**, wie der Nutzer es wollte ("eine
allgemeine Einstellung, wo auch die Sprache und andere zukünftige
Einstellungen sein werden"). Ein Menü je Schalter wäre eine Leiste
voller Menüs.

**4. Hersteller, Material, Name.** Das Profil trägt zwei neue,
freiwillige Felder (`hersteller`, `klasse`); der Import setzt sie, die
Maske zeigt sie, und im Fenster filtern zwei Auswahlmenüs die
Profilliste. Das gewählte Profil bleibt immer sichtbar, auch wenn es
nicht zum Filter passt -- sonst stünde im Menü ein anderer Name als
der, mit dem gerechnet wird.

### Die Nachbearbeitung hing nicht im Ablauf (24.10.2026)

Der Nutzer hat eine Durchsicht von außen eingeholt. Sie hat etwas
gefunden, das **kein Test der Welt gefunden hätte**, weil alle Tests
grün waren: `schwelle_fuer_volumen` und `setze_cad_wieder_ein` standen
gebaut und geprüft da -- und `rechne_projekt` rief keine von beiden.
Geprüft war, dass die Bausteine rechnen. Nicht geprüft war, dass sie
**benutzt** werden.

Das Konzept schreibt die Nachbearbeitung wörtlich vor: "Schwelle per
Bisektion so, dass das Netzvolumen dem Zielvolumen plus dem
Voxelvolumen der geschützten Zonen entspricht [...] Boolean mit dem
CAD [...] **Masse aus dem fertigen Netz**." Nichts davon geschah.

**Was das in Zahlen hieß**, gemessen am Testlauf (560 Elemente, 20
Iterationen):

| | Voxelmodell | fertiges Netz |
|---|---|---|
| vorher | 1,071 g | 0,872 g (−18,6 %) |
| nachher | 1,071 g | 1,071 g |

Der Bericht sagte "Zielmasse erreicht" über eine andere Geometrie als
die, die aus dem Drucker kommt.

**Beim Verdrahten kam ein zweiter Fehler heraus**, der ohne den echten
Lauf nicht aufgefallen wäre: Die Bisektion probierte die Schwelle
0,9999. Ein Lauf über 20 Iterationen hat seine höchste Dichte aber bei
0,95 -- dort blieb kein Material übrig, `zu_netz` brach mit einer
Meldung ab, die vom Zielvolumen gar nicht sprach, und die ganze
Schwellenkorrektur fiel aus. Die obere Grenze richtet sich jetzt nach
dem Feld. Genau dieser Fall steht als Test da.

**Kosten** (`spikes/kosten_nachbearbeitung.py`): Die Bisektion baut
etwa vierzehn geglättete Netze. Bei 46.800 Elementen sind das 0,58 s
gegen 0,03 s für ein einzelnes -- Faktor 18, absolut nichts gegen einen
Lauf von Minuten. Das Ziel wird auf 0,000 Prozent getroffen.

**Scheitern wirft den Lauf nicht weg.** Weder ein unerreichbares
Zielvolumen noch ein fehlgeschlagener Boolean: Es gibt dann das Netz
des vorigen Schritts und eine Warnung im Bericht. Nach einer halben
Stunde Rechnung ist ein Abbruch die schlechteste Antwort.

**Was die Durchsicht sonst noch zu Recht gefunden hat** und was davon
schon vermerkt war: starre Lager (36 Prozent steifer, steht seit M1 im
Merkzettel), keine Wechselwirkung der Versagensmoden, Krümelregel nach
Fläche statt Dicke, der unabhängige Nachweis am Netz nicht im Ablauf.
Dazu zwei **veraltete Aussagen von mir**: ein Kommentar in `lauf.py`
("vorerst abgeschaltet") direkt über der Zeile, die die
Festigkeitsbedingung einschaltet, und der Kopftext der Kommandozeile
("ohne M6 gibt es keinen Festigkeitsnachweis"). Beide berichtigt.

**Und der dritte Fall derselben Art:** Zwei Zeilen hier im Merkzettel
standen noch als offen da ("Zylinder, Hohlzylinder und Quader
anklickbar machen"), obwohl das am 19.10. erledigt wurde -- die
Durchsicht hat daraus eine falsche Empfehlung abgeleitet. Eine
erledigte Zeile, die offen aussieht, kostet nicht nur mich beim
nächsten Mal dieselbe Prüfung; sie führt auch jeden anderen in die
Irre.

### Der Nachweis am fertigen Netz hängt im Lauf (24.10.2026)

Der letzte offene Punkt der Durchsicht, und der ergiebigste: Beim Bauen
sind **zwei Befunde** herausgekommen, die ohne ihn nicht zu sehen
gewesen wären.

**Befund 1: Das gedruckte Teil erreichte Lager und Last nicht.** Steht
oben unter "Lager und Kräfte am Netz" -- gefunden, weil der Nachweis
schon an der ersten Zeile scheiterte.

**Befund 2: Die Auswertevorschrift am Netz ist nicht geeicht.**
Gemessen am Testteil:

| Element | Glättung | Zone | Auslastung |
|---|---|---|---|
| 2,0 mm | 2 mm | 6 mm | 0,849 |
| 2,0 mm | 2 mm | 10 mm | 0,424 |
| 2,0 mm | 4 mm | 6 mm | 0,440 |
| 1,0 mm | 2 mm | 6 mm | 0,835 |

> Diese Tabelle ist am 24.10.2026 **neu gemessen** worden, nach der
> Berichtigung der Lasteinleitung. Vorher standen hier 0,836 / 0,405 /
> 0,446 / 0,806. Der Schluss ändert sich nicht, die Zahlen schon.

Die Zahl hängt **kaum an der Netzfeinheit** (0,849 gegen 0,835) und
**stark an der Vorschrift** (Zone 6 auf 10 mm halbiert sie). Das Konzept
verlangt genau deshalb "eine feste
Auswertevorschrift (Mittelung oder Abstand zur Singularität)" -- unsere
ist aus dem Voxelmodell übernommen (zwei Elementlagen, in Millimeter
umgerechnet) und am Netz nie an Versuchen geprüft worden.

**Deshalb trägt jede Zahl aus dem Nachweis diesen Satz**, im Bericht
wie in der Warnung. Eine Abweichung von +171 Prozent gegen das
Voxelmodell liest sich sonst wie Physik; sie ist die Vorschrift.

**Was der Nachweis kostet** (Testteil, 560 Elemente, 150 Iterationen):
0,5 s vernetzen, 2,1 s rechnen gegen 19,4 s Lauf. Die Nachgiebigkeit
ist netzkonvergent: 21,86 N*mm bei 2 mm gegen 21,90 bei 1,5 mm
Elementen, 0,2 Prozent auseinander. `--kein-nachweis` schaltet ihn ab.

**Wie er an die Randbedingungen kommt.** Der bisherige Nachweis rechnete
nur mit `Nachweisfall` -- Lager und Last als Ebenen, eine
Vergleichsvorrichtung. Die echte Aufgabe hat Zylinder, Ebenen und
Quader. Dass es trotzdem geht, liegt daran, dass die Auswahlobjekte auf
**Koordinaten** rechnen (`abstand`, `enthaelt`) und nicht auf Voxeln;
dasselbe gilt für `knotenkraefte`. Angewandt werden sie auf die
Freiheitsgrade der Basis, nicht auf die Netzecken -- quadratische
Tetraeder haben Mittenknoten.

**Offen bleibt:** die Auswertevorschrift am Netz zu eichen. Dafür
braucht es Versuche, nicht Rechnungen.

### Die Wechselwirkung der Versagensmoden, als Auskunft (24.10.2026)

Der letzte Punkt der Durchsicht. Das Maximalspannungs-Kriterium stellt
jede der fünf Moden einzeln gegen ihre Festigkeit und nimmt die größte.
Es sieht damit nicht, dass **Querzug und Zwischenschichtschub auf
dieselbe Schwachstelle wirken**: Der eine zieht die Grenzfläche
zwischen zwei Schichten auseinander, der andere schiebt sie
gegeneinander.

**Das Kriterium bleibt, wie es ist**, und zwar nicht aus Bequemlichkeit:
Das Konzept legt es fest und lässt Tsai-Wu oder Hoffman erst zu, "wenn
Messungen des Nutzers eine Wechselwirkung zeigen". Ohne Versuche am
eigenen Werkstoff wäre jede Wahl geraten -- und sie würde über die
Sicherheit entscheiden.

**Was dazukommt, ist eine Zahl im Bericht:**

    f_w = sqrt((sigma_zz+/Zt)^2 + (tau/S)^2)

Sie braucht **keinen neuen Kennwert** (Zt und S stehen im Profil) und
kostet nichts (dieselben Spannungen, dieselbe Glättung, dieselbe
Stelle). Sie liegt zwischen dem Maximum der beiden Moden und dessen
Wurzel-zwei-fachem: gleich, wenn nur eine wirkt, am höchsten, wenn
beide gleich stark sind. Damit sieht ein Nutzer, **ob ihn die
Vereinfachung überhaupt betrifft** -- und das ist die Antwort auf die
Frage, ob sich Versuche lohnen.

Druck quer zur Schicht zählt nicht mit: Er presst die Schichten
zusammen und delaminiert nicht.

### Die Lasteinleitung im Netznachweis war falsch (24.10.2026)

Aus einer Durchsicht von außen, nachgeprüft und bestätigt. Der Nachweis
am fertigen Netz leitete die Last mit `fem.lasten.knotenkraefte` ein,
also **zu gleichen Teilen auf die Knoten**. Auf dem Voxelgitter ist das
richtig. Auf quadratischen Tetraedern ist es falsch: Eck- und
Seitenmittenknoten tragen verschiedene Anteile, bei P2 sind die der
Ecken negativ.

**Das Ärgerliche daran:** Die richtige Funktion lag daneben.
`validation/tetraeder_fe.flaechenlast` rechnet das Flächenintegral, und
**ihr eigener Docstring beschreibt genau diesen Fehler**, samt Messung.
Ich habe sie beim Bau des Nachweises nicht genommen.

Nachgemessen am einachsigen Zug mit bekanntem Modul (3000 MPa):

| Netz | Ordnung | Flächenintegral | gleiche Knotenkräfte |
|---|---|---|---|
| 2x2x2 | P2 | 3000,0 | 2568,3 (-14,4 %) |
| 4x4x4 | P2 | 3000,0 | 2796,2 (-6,8 %) |
| 8x8x8 | P2 | 3000,0 | 2917,8 (-2,7 %) |

**Die Summe der Kräfte stimmte die ganze Zeit** -- und genau das hat der
alte Test geprüft. Eine Lastverteilung wird hier ab sofort gegen einen
**bekannten Spannungszustand** geprüft, nicht gegen ihre Resultierende
(Lektion 30: Ein Test prüft, was man sich vorgestellt hat).

**Am echten Bauteil ist es weniger** (Testteil, 150 Iterationen):
Nachgiebigkeit 21,86 -> 22,48 N*mm (+2,85 %), Auslastung 0,836 ->
0,849 (+1,49 %). Der Grund ist die Auswertung selbst: Die
Lasteinleitungszone wird ohnehin ausgenommen, und dort sitzt der Fehler.

### Was beim Messen nebenbei herauskam

**1. Der rohe Spitzenwert war gar keine Singularität.** Bis heute stand
in `VORSCHRIFT_UNGEEICHT` und im Notizbuch, er sei eine Singularität an
der Kante: 45,8 bei 2 mm, 27,9 bei 1 mm Elementen. Mit integrierter
Flächenlast sind es **3,1 und 1,4** -- und er **fällt** mit feinerem
Netz, statt zu wachsen. Eine Singularität tut das Gegenteil. Die Spitze
kam aus den punktförmigen, teils negativen Eckkraftanteilen der alten
Einleitung: ein Artefakt des Werkzeugs, keine Eigenschaft der Aufgabe.
Die ganze Tabelle der Vorschriftsempfindlichkeit ist neu gemessen.

**2. `facets_satisfying` nimmt Innenfacetten mit.** Der Vorgabewert von
`boundaries_only` ist `False`. Bei einer Toleranz in der Größe einer
Elementkante liegen reichlich Innenfacetten in der Auswahl, und eine
Traktion auf einer Innenfacette zöge den Werkstoff von innen
auseinander. Auf der Stirnfläche eines Würfels fällt das nicht auf --
deshalb hat es die vorhandene `flaechenlast` so lange überlebt.

**3. Ein Drittel der Lastfläche steht quer.** Gemessen am Testteil:
283 Randfacetten, 119,42 mm^2, davon **105 Facetten mit 37,33 mm^2
(31,3 %) quer zur Auswahlnormalen** (|cos| < 0,5). Die Auswahl greift
mit ihrer Toleranz von einer Voxelkante um die Kante herum, und dort
wirkt die Last als Schub statt als Zug. **Das ist nicht neu** -- die
Knotenfassung traf dieselben Punkte -- aber es war nie gemessen.
Offen; siehe unten.

**4. Ein Drittel der Lagerknoten liegt innen.** 814 Knoten gesperrt,
davon **267 (32,8 %) nicht auf der Oberfläche**. Eine Lagerung, die ins
Bauteil hineingreift, versteift es. Offen; siehe unten.

> Der erste Anlauf zu dieser Zahl war falsch: Ich zählte nur die
> P1-Eckknoten der Randfacetten als "auf dem Rand" und kam damit auf
> 668 angeblich innenliegende Knoten. Bei P2 sitzen auch die
> Kantenmitten der Randfacetten auf der Oberfläche.

### Drei Modelle statt zweier Zahlen (24.10.2026)

Der Nachweis verglich seine Nachgiebigkeit mit `ergebnis.nachgiebigkeit`
-- dem **grauen** Optimierungsentwurf mit Strafexponent. Dazwischen
liegen Binarisierung, Glättung und der CAD-Schnitt. Die Prozentzahl
vermischte vier Unterschiede zu einem.

Die Nachgiebigkeit des **binarisierten** Voxelmodells fällt in der
Festigkeitsprüfung ohnehin an; sie wird dort jetzt herausgegeben und
ist der Vergleichswert. Am Testteil:

| Modell | Nachgiebigkeit |
|---|---|
| Entwurf, grau, mit Strafexponent | 28,37 N*mm |
| binarisiertes Voxelmodell | 14,22 N*mm |
| exportiertes Netz | 22,48 N*mm |

**Das Vorzeichen kehrt sich um.** Gegen den Entwurf gerechnet war das
Netz 21 Prozent *steifer*, gegen das binarisierte Voxelmodell ist es
**58 Prozent weicher**. Die alte Zahl war kein ungenauer Vergleich,
sondern einer zwischen zwei verschiedenen Bauteilen.

### Zwei stille Fehler im selben Weg

**Division durch null.** Scheiterte die Festigkeitsprüfung, ging `0.0`
als Vergleichswert in den Nachweis, und `abweichung_auslastung` rechnete
`netz / 0.0`. Das warf einen `ZeroDivisionError` -- nach dem ganzen
Lauf, und genau in dem Fall, in dem der Nachweis am dringendsten
gebraucht wird. Fehlende Werte sind jetzt `None`, und Bericht wie
Konsole schreiben "kein Vergleichswert" statt einer Zahl, die nach
Ergebnis aussieht.

**Zwei Schwellen.** Die Nachbearbeitung sucht die Binarisierungsschwelle,
die das Zielvolumen trifft; am Testteil ist das **0,4203**. Die
Festigkeitsprüfung nahm ihren Vorgabewert 0,5. Geprüft wurde damit ein
anderes Bauteil als das exportierte. `pruefe_festigkeit` hatte den
Parameter die ganze Zeit -- er wurde nur nicht übergeben.

### Was offen bleibt

- **Die Auswahl greift um die Kante** (Befund 3 oben). Eine Toleranz
  von einer Voxelkante ist für Knoten großzügig und für Facetten zu
  großzügig. Eine Abhilfe wäre, Facetten nach ihrer Normalen zu
  verwerfen -- das ist aber eine Festlegung, keine Reparatur, und sie
  gehört zuerst ins Konzept.
- **Die Lagerung greift ins Bauteil** (Befund 4 oben). Lager nur auf
  Randfacetten zu setzen wäre die saubere Fassung. Das ändert die
  Steifigkeit des Nachweismodells und damit jede Vergleichszahl; also
  erst messen, dann entscheiden.
- Beides zusammen mit der **Eichung der Auswertevorschrift**, die
  ohnehin Versuche braucht.

### Bedienung, überholte Sätze, Pakete (24.10.2026)

Der zweite Teil der Durchsicht von außen. Lauter kleine Dinge, aber
zwei davon haben Nutzer wirklich getroffen.

**Der dokumentierte Befehl funktionierte nicht.** README und
Moduldokumentation nannten `python -m strukturoptimierer pruefe`,
angemeldet war nur `prüfe` mit Umlaut. Der Aufruf scheiterte mit
"invalid choice" -- und zwar seit es ihn gibt. **Kein Test hat es
gemerkt**, weil alle `haupt` direkt aufrufen und dabei die Umlautform
tippen; niemand hat die Zeile aus dem README je abgetippt.

`pruefe` ist jetzt der Hauptname, `prüfe` bleibt als Zweitname gültig.
Die übrigen Befehle heißen längst ohne Umlaut (`oberflaeche`) -- `prüfe`
war der Ausreißer.

Der eigentliche Gewinn ist aber nicht die Schreibweise, sondern der
Wächter: `cli.baue_zerleger()` gibt die angemeldeten Befehle heraus,
und ein Test liest jeden Namen hinter `python -m strukturoptimierer`
aus README und Moduldokumentation und prüft, dass es ihn gibt. Das
fängt den nächsten Fall, egal welcher Befehl es ist.

**Zwei Sätze beklagten, was es schon gab.** Am Vortag war der Nachweis
am fertigen Netz eingebaut worden -- und die Stellen, die sein Fehlen
beklagten, blieben stehen: die Moduldokumentation von `cli.py` und die
Zeile "Nachweis" in den Modellannahmen, die **im Bericht erscheint**.
Ein Leser bekam also im selben Bericht den Netznachweis und den Satz,
es gebe ihn nicht.

Die `cli.py`-Stelle wiederholt den Satz jetzt nicht mehr, sondern
verweist auf `projekt.FEHLT_NOCH`. Für README und `FEHLT_NOCH` gibt es
den Gleichlauftest schon (`TestDieLueckeStehtNurEinmal`); eine dritte
Kopie wäre die dritte Gelegenheit zum Auseinanderlaufen (Lektion 27).
Für die Modellannahmen gibt es jetzt auch einen Test.

**`mypy` prüfte nichts.** Die strikte Einstellung stand seit M0 in
`pyproject.toml` und lief ins Leere: Ohne `py.typed` meldet mypy
"cannot be type checked due to missing py.typed marker" und gibt **null
Fehler** zurück -- was wie Erfolg aussieht. Mit Marker sind es 346 in
60 Dateien.

Davon sind 173 fehlende Annotationen (Typabdeckung, keine Reparatur)
und etwa 66 konkrete Typprobleme. **Die fünf verdächtigsten habe ich
nachgesehen; keines ist ein Defekt** -- durchweg Stellen, an denen mypy
eine Verengung nicht sieht (ein `float | None`, das vorher geprüft
wurde; ein Attribut, das im Zweig gesetzt wird; eine Union, deren
Variante an einem Merker hängt). Ein einziger Fund war echt und
behoben: In `bericht.py` hießen zwei aufeinanderfolgende Schleifen
beide `for name, wert`, die eine über Text, die andere über Zahlen.
Kein Fehler zur Laufzeit, aber eine Falle beim Lesen.

Die 21 Meldungen über fehlende Stubs sind jetzt **einzeln** behandelt
statt pauschal: Ein globales `ignore_missing_imports` verdeckt auch
einen Tippfehler im eigenen Importpfad. Für scipy, yaml und shapely
gäbe es Stub-Pakete; das wären neue Abhängigkeiten und bleibt offen.

**Zwei Pakete fehlten, eines war zu viel.** `pyproject.toml` nannte
weder `scikit-fem` (den Nachweisrechner) noch `rtree` (das trimesh für
`contains()` braucht) -- beide standen nur in `environment.yml`. Wer dem
pip-Befehl aus der Anleitung folgte, bekam ein Programm, das erst nach
dem halben Lauf an einem ImportError scheitert.

Umgekehrt stand `pymeshfix` als Pflicht in derselben Gruppe, obwohl der
Code an **zwei** Stellen begründet, dass er es nicht nimmt und wegen
**AGPL-3** auch nicht nehmen soll. Eine ungenutzte AGPL-Abhängigkeit ist
keine Kosmetik. Ebenso überholt: der Kommentar, `pythonocc-core` sei der
STEP-Leser -- STEP läuft längst über Gmsh, das OpenCASCADE selbst
mitbringt.

**Prozentwerte folgten der Dezimaleinstellung nicht.** `_anteil`
ersetzte den Punkt hart durch ein Komma. In einem englischen Bericht
stand dann "+58,12 %" neben "22.48 N*mm" -- genau der Zahlendreher, vor
dem die Einstellung schützen soll, die wir dafür gebaut haben.

**Der Export liegt im Druckkoordinatensystem**, nicht in der CAD-Lage.
Das weicht von der Konvention ab ("zurückgedreht wird erst beim
Export") und ist richtig so: Abnehmer des STL ist der Slicer. Der
Fehler war nicht die Wahl, sondern dass sie **nirgends stand**. Jetzt
steht sie im README und bei `schreibe_stl`.

### Die Lektion aus beiden Teilen

Beide Durchsichten von außen haben Dinge gefunden, die unsere 1.900
Tests nicht finden konnten -- und zwar aus demselben Grund: **Ein Test
prüft, was man sich vorgestellt hat.** Wir haben uns vorgestellt, die
Lasteinleitung müsse die richtige Summe ergeben, und das geprüft. Wir
haben uns vorgestellt, der Befehl werde über `haupt` aufgerufen, und
das geprüft. Beide Vorstellungen waren falsch, und beide Tests waren
grün.

Was dagegen hilft, ist nicht mehr Tests derselben Art, sondern Tests
gegen eine **unabhängige Wahrheit**: ein bekannter Spannungszustand
statt einer Resultierenden, die abgetippte Zeile aus der Anleitung
statt des Funktionsaufrufs.

### Ein Gesamtstatus, der nicht immer "Fertig" sagt (24.10.2026)

`rechne_projekt` gab **immer 0** zurück, und die Oberfläche meldete
pauschal "Fertig" -- auch wenn der CAD-Boolean gescheitert war, die
Festigkeitsprüfung nicht lief, Lager oder Kraft das fertige Netz nicht
erreichten oder der Nachweis ausfiel. Das fail-soft-Verhalten selbst
ist richtig und bleibt: Nach einem langen Lauf sind Dateien und Bericht
das Wertvolle. Aber **"Rechnung beendet" und "Bauteil geprüft" sind
zwei Zustände**, und es gab nur einen Rückgabewert für beide.

Jetzt hat jeder Schritt einen von vier Zuständen -- `bestanden`,
`beanstandet`, `nicht_ausfuehrbar`, `nicht_angefordert` --, und daraus
folgt der Rückgabewert (0, 2, 3; die 1 bleibt dem Programmfehler).
Alles steht in `status.json` und ganz oben im Bericht.

**Die Probe aufs Exempel kam sofort.** Der Prüfkörper der
Kommandozeilentests -- ein 24 × 12 × 6 mm Quader bei 2 mm Voxelkante --
liefert jetzt **3**, und zwar zu Recht:

| Schritt | Zustand |
|---|---|
| nachbearbeitung | bestanden |
| netzpruefung | bestanden |
| erreichbarkeit | **beanstandet** -- Kraft 8,660 mm neben dem Teil |
| bruecken | **beanstandet** -- 1 Stelle |
| mindestdicke | **beanstandet** -- 0,80 % der Fläche |
| festigkeit | bestanden |
| netznachweis | **nicht_ausfuehrbar** -- die Kraft trifft das Netz nicht |

Das war die ganze Zeit so. `code == 0` hat es nur nie gesagt -- und
drei Tests prüften genau diese 0, in der Meinung, sie hiesse "der Weg
ging durch". Sie hiess beides zugleich. Jetzt prüfen sie, was sie
meinen: dass kein Programmfehler auftrat und die Datei zum
Rückgabewert passt.

**Was bewusst nicht einfliesst:** die Abweichung des Netznachweises zum
Voxelmodell und die Wechselwirkung der Versagensmoden. Beides ist
Auskunft. Solange die Auswertevorschrift ungeeicht ist, wäre sonst
jeder Lauf rot -- und ein Signal, das immer leuchtet, ist keines.

### "Hält" heisst nicht überall dasselbe (24.10.2026)

Im Bericht stand ein nacktes "hält", entschieden mit dem mittleren
Materialwert. Bei `datenqualitaet: 1` -- angesetzte Werte, nicht
gemessene -- ist das keine konservative Aussage, sondern eine Zusage,
die niemand decken kann.

**Das Kriterium bleibt**, wie das Konzept es festlegt. Geändert ist nur
das Wort, und das kostet nichts: Alle drei Materialstufen werden
ohnehin gerechnet, die Datenqualität steht im Profil. Vier Stufen:
überschritten / eingehalten, auch mit ungünstigen Werten / eingehalten,
hängt an der Materialstreuung / Grenze eingehalten -- keine belastbare
Festigkeitsaussage.

Schlechte Daten machen aus einem Riss keine Unsicherheit: Reisst schon
der mittlere Wert, bleibt "überschritten" stehen, und der Vorbehalt
kommt dahinter.

### Zulässigkeit beim Abbruch, als Auskunft (24.10.2026)

`darf_abbrechen` sieht auf Fortsetzung, Änderung der Entwurfsvariablen
und Grauanteil -- genau diese drei nennt das Konzept. Volumen- und
Festigkeitsbedingung gehen **nicht** ein; ein Lauf kann damit
"konvergiert" melden und die Bedingung reissen.

Das Kriterium zu ändern wäre eine Konzeptabweichung. Sichtbar zu machen
ist keine: Bericht und Konsole sagen jetzt, ob beim Abbruch Masse und
Festigkeitsbedingung eingehalten waren, und bei "konvergiert" **und**
verletzt gibt es eine Warnung. An der Iterationsgrenze nicht -- dort
sagt `pruefe_konvergenz` schon, was los ist, und zwei Warnungen zu
derselben Sache sind eine zu viel.

Die Toleranz für die Masse ist 1 Prozent, und das ist nicht geraten:
Gemessen liegt ein durchgelaufener Lauf bei **0,01 Prozent** neben der
Zielmasse. Ein Prozent ist das Hundertfache davon.

### Checkpoint-Kennung und Überschreibschutz (24.10.2026)

Die Kennung trug den Hash der **Konfigurationsdatei**. Ändert sich das
STEP oder das Materialprofil bei unveränderter Konfiguration, galt der
Checkpoint weiter als passend -- und `fortsetze` rechnete bitgenau an
einem anderen Bauteil weiter. Jetzt stehen die Inhaltshashes beider
Dateien mit drin, über **Bytes** gebildet: STL und STEP sind teils
binär, und ein Hash, der sich beim Kopieren ändert, taugt nicht.

Und jeder Lauf schrieb nach `ergebnis` neben der Konfiguration und
überschrieb den vorigen ohne Nachfrage. Nach einer halben Stunde
Rechnen ist das stiller Datenverlust. Jetzt bricht der Lauf ab;
`--ueberschreiben` erlaubt es, `--ausgabe` weicht aus, `fortsetze` ist
ausgenommen. Im Fenster wird gefragt.

### mypy: von null auf 301 (24.10.2026)

Mit dem `py.typed`-Marker prüft mypy wieder etwas: 346 Meldungen. Mit
den Stub-Paketen (`scipy-stubs`, `types-PyYAML`, `types-shapely`, alle
in der Gruppe `dev`) fielen die 21 Meldungen über fehlende Stubs weg --
339. Nach den Annotationen der Kernschnittstellen sind es **301**.

`fem`, `strength`, `core`, `config`, `design` und `optimize` tragen
jetzt keine fehlenden Annotationen mehr, `validation` ist von 35 auf 14
gefallen (der Rest sind innere Formfunktionen von scikit-fem, bei denen
eine Annotation nichts erklärt). Offen bleiben `ui` (37),
`geometry_in` (27) und `manufacturing` (19). mypy ist **kein**
Pflicht-Prüfschritt in `CLAUDE.md` -- so entschieden, damit kein halber
Stand die Suite rot färbt.

### Die Oberfläche am lebenden Nutzer (24.10.2026)

Der Nutzer hat das Programm zum ersten Mal selbst durchgeklickt. Was
dabei herauskam, hätte kein Test gefunden -- es waren durchweg Dinge,
die man nur merkt, wenn man vor dem Fenster sitzt und etwas vorhat.

**1. "Ich finde keinen Knopf, um 3D-Modelle zu importieren."** Gab es
nicht. Das Dateimenü kannte `Öffnen` mit dem Filter `*.yaml`; wer
anfangen wollte, musste die Konfiguration von Hand schreiben. Das
Programm konnte ein bestehendes Projekt bearbeiten, aber keines
anlegen -- und niemandem von uns ist das aufgefallen, weil wir immer
mit einer vorhandenen YAML gearbeitet haben.

**2. "Im Werkstoffmenü steht nichts."** Folge von 1: Der Profilordner
wurde **relativ zur Konfigurationsdatei** gesucht. Ohne Datei kein
Bezugspunkt, keine Profile. Beim Nachsehen kam ein dritter Befund
dazu, den man im Projektordner nie bemerkt: Die 14 Profile lagen in
`materials/` neben dem Quelltext und waren nicht als Paketdaten
deklariert. **Eine installierte Fassung hätte gar keine Profile
gehabt.**

**3. "Wenn ich eine STEP lade, sehe ich sie nicht."** Die ganze
3D-Ansicht hing an `baue_aufgabe` -- und das scheitert ohne Lager.
Nur werden Lager im Fenster **angeklickt**; dafür muss das Teil erst
zu sehen sein. Ein Henne-Ei-Problem, das erst durch den neuen Einstieg
entstand. Dazu meldete sich der Abbruch als
`need at least one array to concatenate`: eine rohe NumPy-Meldung in
einem Dialogfenster.

**4. "Das Bauteil ist schwer zu erkennen, keine sichtbaren Kanten."**
Der Körper war halbdurchsichtig und ohne Kanten. Jetzt werden
Konturkanten ab 25 Grad Knick gezeichnet -- am Testteil **2.318
Kantenstücke aus 329.968 Dreiecken**, also die echten Kanten und nicht
das Facettennetz. Und in der Vorschau ist das Teil massiv: Die
Durchsicht ist dafür da, Zonen und Lager **im** Körper zu zeigen, und
in einem frischen Entwurf liegt nichts darin.

**5. "Das Festlegen der Lager und Kräfte ist umständlich."** Die
Ursache war nicht die Bedienung, sondern dass **Markierungen bis zum
"Übernehmen" unsichtbar blieben** -- und das braucht eine vollständige
Aufgabe. Man setzte das erste Lager blind und sah es erst, wenn auch
die Kraft stand.

**6. "Das Teil dreht sich beim Markieren mit."** Markieren und Drehen
lagen beide auf der linken Maustaste. Jetzt dreht das gedrückte
Mausrad. Die linke Taste ganz abzuschalten geht nicht: pyvista kennt
nur fünf Aktionen, und `None` bedeutet dort "Vorgabeverhalten".

**7. Ein Absturz, den der Nutzer nur als "nichts passiert" erlebt hat.**
Im Protokoll des Fensters stand dreimal:

    IndexError: list index out of range
    self._protokolliere(f"Markiert: {self._neue[-1][0]} ...")

Nach dem Klick las die Protokollzeile ungeprüft den letzten Eintrag.
Wer den Markierdialog abbricht, hat nichts markiert -- bei leerer Liste
flog der Fehler aus dem Klickempfänger, und pyvista fing ihn als
Warnung ab. Ein **latenter Fehler von Anfang an**, erreichbar nur beim
allerersten Markieren mit Abbruch; vorher kam niemand dorthin, weil der
Klick ohne fertige Aufgabe schon früher ausstieg.

### Der Hover, und warum er nicht gebaut wurde

Der Nutzer wünschte sich, dass die Fläche unter dem Mauszeiger die
Farbe wechselt. Gemessen am Testteil, bevor gebaut wurde:

| Schritt | Zeit |
|---|---|
| nächstes Dreieck finden | 201 ms |
| Fläche wachsen lassen | 1.053 ms |
| zusammen | **≈ 1,25 s** |

Bei 329.968 Dreiecken, und das bei **jeder** Mausbewegung. Das Fenster
stünde über eine Sekunde still, jedes Mal. Dieselbe Zahl erklärt das
gemeldete "hoprig": Jeder Markierklick kostet diese 1,25 s.

Der Hover braucht also zuerst die Geschwindigkeitsarbeit -- gröberes
Netz für die Vorschau (sie dient dem Ansehen, nicht dem Rechnen) und
eine schnellere Flächensuche. Die Messung sagt, wo es klemmt; gebaut
ist nichts davon.

### Was die Lektion daran ist

Alle sieben Befunde kamen aus **einer** Sitzung vor dem Fenster. Keiner
wäre durch mehr Tests derselben Art gefunden worden: Die Tests rufen
Methoden auf, ein Nutzer sucht einen Knopf. Das ist dieselbe Lektion
wie beim Befehl `pruefe`, der nie funktionierte, weil kein Test die
Zeile aus der Anleitung abtippte -- nur diesmal für die Oberfläche.

### Das Markieren, achtzehnmal schneller (24.10.2026)

Der Nutzer meldete das Markieren als "hoprig", und die Hervorhebung
beim Hovern war damit gar nicht zu bauen. Gemessen, bevor etwas
geändert wurde (Testteil `examples/Test 1.step`, 329.968 Dreiecke):

| Posten | vorher |
|---|---|
| Nachbarschaft aufbauen | 874 ms |
| Fläche wachsen lassen | 81 ms |
| nächstes Dreieck suchen | 200 ms |
| **ein Markierklick** | **1.253 ms** |

Drei Änderungen, jede einzeln nachgemessen:

**1. Die Nachbarschaft lief über eine Python-Schleife** durch eine
halbe Million Kantenpaare -- 874 ms, und zwar bei **jedem** Klick neu,
denn gespeichert wurde nichts. Jetzt liegt sie als zusammenhängende
Felder vor (Anfang je Dreieck plus ein Feld aller Nachbarn, wie bei
einer dünnbesetzten Matrix) und wird einmal je geladenem Bauteil
gebaut: 874 → 298 ms, und ab dem zweiten Klick 0 ms.

**Dabei fiel ein Fehler auf, der nichts mit Geschwindigkeit zu tun
hat:** Die alte Fassung sah nur **aufeinanderfolgende** Kantenpaare an.
Teilen sich drei Dreiecke eine Kante -- in echten STL kommt das vor --,
verband sie nur zwei der drei Paare. Ein Test gegen eine naiv
hingeschriebene Vergleichsrechnung hält das jetzt fest.

**2. Die Flächensuche ist keine Breitensuche mehr.** Die Frage "welche
Dreiecke hängen über flache Kanten zusammen" ist für **alle**
Startdreiecke dieselbe: geknickte Kanten wegwerfen,
Zusammenhangskomponenten des Rests bilden. Das rechnet scipy in einem
Rutsch, und die gesuchte Fläche ist die Komponente des angeklickten
Dreiecks.

**3. Das nächste Dreieck muss nicht gesucht werden.** Der Picker hat
die Zellennummer ohnehin. Sie gilt nur in *seinem* Datensatz -- also
wird nachgeprüft, ob der getroffene Punkt wirklich auf diesem Dreieck
des Bauteilnetzes liegt (0,4 ms, eine Rechnung über ein Dreieck), und
sonst gesucht wie bisher. 200 → 0,4 ms.

Nachher:

| Posten | vorher | nachher |
|---|---|---|
| Nachbarschaft | 874 ms | 0 ms (einmal je Bauteil: 420 ms) |
| Fläche | 81 ms | 69 ms |
| nächstes Dreieck | 200 ms | 0,4 ms |
| **ein Klick** | **1.253 ms** | **70 ms** |

### Der Fehler, den nur die Nachher-Messung gefunden hat

Der erste Versuch, die Breitensuche zu vektorisieren, machte sie
**sechsmal langsamer**: 81 → 478 ms. numpy auf Feldern mit drei
Einträgen, einmal je Knoten, kostet mehr Verwaltung als es an Rechnung
spart -- und die Fläche hat 34.830 Knoten.

Hätte ich nur vorher gemessen und nicht nachher, stünde das jetzt als
"Optimierung" im Projekt, zusammen mit einer plausibel klingenden
Begründung. **Genau dafür verlangt die Regel beide Zahlen.** Die
Warnung steht im Docstring von `_wachse`, damit sie niemand noch
einmal macht.

### Und ein Absturz, den die Verbesserung selbst verursacht hat

Die Konturkanten für die Lesbarkeit sind **Linien** und liegen vor dem
Körper. Der Picker nimmt, was er zuerst trifft, und an Linien gibt es
keine Flächennormale:

    TypeError: Normals cannot be computed for PolyData containing only
    vertex cells (e.g. point clouds) and/or line cells.

Dreimal im Protokoll des Fensters, und für den Nutzer sah es wieder
aus wie "der Klick tut nichts". Der Picker sieht jetzt nur noch das
Bauteil. **Das löst nebenbei eine offene Unsicherheit:** Die
Zellennummer zählt damit garantiert im Bauteilnetz, der schnelle Weg
greift also verlässlich und fällt nicht auf 264 ms zurück.

**Zweimal hintereinander derselbe Fehlertyp** -- ein Klickempfänger,
der still abstürzt, während der Nutzer nur "nichts passiert" sieht.
Die Tests können das Zusammenspiel von Picker und Szene nicht
nachstellen; gefunden hat es beide Male der Nutzer. Was dagegen hilft,
ist nicht mehr Tests derselben Art, sondern das Protokoll des Fensters
nach jedem Lauf anzusehen -- dort standen sie beide.

### Was zwei fremde CAD-Programme gelehrt haben (25.10.2026)

Der Nutzer gab zwei offene Projekte als Anregung: **Extrudo**
(TypeScript, three.js, OpenCASCADE als WASM-Kern) und **SolidCraft**
(Rust, egui, eigener B-Rep-Kern `truck`). Gelesen wurde nicht das
README, sondern der Quelltext.

**Der wertvollste Fund war eine Diagnose, keine Technik.** Extrudo
führt vom Kern bis in den Viewer `faceRanges` -- je CAD-Fläche einen
Bereich von Dreiecken mit bleibender Kennung
(`packages/kernel/src/mesh.ts`). Daraus baut es ein flaches Feld
Dreieck → Fläche (`apps/web/src/selection/pick.ts:207`); "welche Fläche
liegt unter dem Zeiger" ist ein Indexzugriff.

Damit war zu sehen, dass **unsere 25-Grad-Schwelle kein Verfahren ist,
sondern ein Ersatz für weggeworfene Information**: Gmsh kennt die
Flächen des STEP, wir ließen es ein STL schreiben. Der Unterschied ist
nicht nur Tempo -- die Schwelle entschied mit, wie groß ein
geschützter Bereich wird, und damit, wie viel Material die Optimierung
nicht anfassen darf.

Gemessen am Testteil nach der Umstellung auf MSH: 9 Flächen statt
einer Heuristik, 83.000 statt 329.968 Dreiecke, der Vorrat kostet
0,0 ms statt 420, eine Bohrung ist in 1,9 ms bestimmt mit r = 2,500 mm
(die von Hand abgelesene Wahrheit).

**Zwei weitere Techniken übernommen:**

- Eingefärbt wird die **Geometrie selbst** über ein Farbattribut, nicht
  über Akteure darüber (`apps/web/src/viewport/Bodies.tsx`). Das
  schließt die Fehlerklasse aus, an der wir zweimal gescheitert sind:
  Der Picker traf die Überlagerung statt des Bauteils.
- SolidCraft führt **acht Mausbelegungen**, benannt nach den
  Programmen, aus denen die Nutzer kommen
  (`crates/ui-egui/src/prefs.rs`). In keiner einzigen dreht die linke
  Taste. Unsere Belegung folgt jetzt SolidWorks, wie vom Nutzer
  verlangt.

### Die Befehlsleiste (25.10.2026)

Der Nutzer schickte ein Bild der Fusion-Leiste: "jede Funktion einen
Button". Übernommen ist weniger das Aussehen als das **Datenmodell**.
SolidCraft beschreibt seine Leiste als Tabelle
(`crates/ui-egui/src/workspace.rs`):

    Section { tab: "MODEL", panel: "CREATE", promoted: 3,
              ids: &["solid.extrude", "solid.revolve", "solid.hole"] }

Reiter, Gruppe, wie viele Befehle einen eigenen Knopf bekommen, der
Rest ins Aufklappmenü -- dazu eine Ausweichregel für schmale Fenster
(Knöpfe → eingeklappt → »-Menü).

Bei uns dasselbe, **ohne Reiter**: Fusion hat mehrere hundert Befehle,
wir rund fünfzehn. Sechs Gruppen nebeneinander, Überschrift darunter.

**Die Markierarten sind jetzt Knöpfe.** Vorher ein Auswahlmenü -- und
der Nutzer hat es nicht gefunden, er fragte, wie man denn Flächen
markieren solle. Die Knöpfe rasten ein und schließen sich gegenseitig
aus; welcher gedrückt ist, zeigt den Zustand. Das konnte das Menü
auch, nur sah es niemand.

Die sechzehn Symbole sind mit QPainter gezeichnet -- ein Symbolsatz
wäre eine neue Abhängigkeit, und seine Symbole passen selten zu
"Lager" und "Kraft". Sie tragen **die Farben der Szene**: Lager blau,
Kraft rot, geschützt grün, dieselben wie im Bild. Ein Test hält das
zusammen.

### Warum SolidCraft in Rust ist -- und was das für uns heißt

Im Projekt steht es nirgends ausdrücklich. Sichtbar ist die
Auswahlregel: In der `Cargo.toml` steht bei einem Symbol-Rasterisierer
der Kommentar "pure Rust, builds for wasm", und danach ist alles
gewählt -- `truck` statt OpenCASCADE, `egui` statt Qt, `wgpu` statt
OpenGL, ein Zeitersatz, weil "std panics on wasm32". `cargo xtask ci`
prüft wasm mit.

Das Ziel ist ein Quelltext für Desktop, Browser, CLI und MCP. Der
Preis ist ein junger Kern gegen OpenCASCADEs dreißig Jahre -- dass sie
ihn zahlen, zeigt das Gewicht der Regel. Extrudo entscheidet beim
gleichen Ziel umgekehrt: OpenCASCADE behalten und selbst nach WASM
übersetzen.

**Wir sitzen auf derselben Entscheidung, ohne sie getroffen zu
haben.** Wir nutzen OpenCASCADE über gmsh, und genau deshalb rufen wir
gmsh als externes Programm auf, statt es einzubinden -- daher gibt es
`gmsh_benutzbar()`, und daher kann ein Lauf an einem fehlenden
Programm scheitern. Für ein Desktop-Werkzeug ist das richtig; die
Lehre ist nicht die Sprache, sondern dass beide Projekte **eine Regel
haben**, an der jede Abhängigkeit gemessen wird.

---

## Eigene Fehler und was daraus folgt

Chronologisch. Die Lehren stehen gebuendelt am Ende.

| # | Fehler | Wie er auffiel |
|---|---|---|
| 1 | Spike C: Zug nur auf einer Stirnfläche -- kein Gleichgewicht, Spannungen -20 bis +78 MPa statt 10 | Zahlen waren offensichtlich unsinnig |
| 2 | Spike C: Leser der .dat-Datei stolperte über die angehaengte Spalte "OR1" | Abbruch mit "kein Block gefunden" |
| 3 | `finde_programm` verliess sich auf `CONDA_PREFIX`; ohne aktivierte Umgebung nicht gesetzt | Direktaufruf der python.exe scheiterte |
| 4 | Vorabmessung Loeser: Last sass in einem leeren Element, dadurch war das **relative** Abbruchkriterium des CG trivial erfuellt -- gemeldet wurden 0,11 s statt 1,3 s, also Faktor 400 statt 35 | Nachpruefung am echten Residuum |
| 5 | Spike A: Gitter 60x31x31 -- pyMOTOs Mehrgitter verlangt gerade Kanten, genau dieser Loeser fiel aus der Messreihe | Meldung "must be divisible by 2" |
| 6 | Spike A: ctypes ohne `argtypes`, Prozess-Handle auf 32 Bit verstuemmelt, Speicher immer `nan` | Spalte war leer |
| 7 | Test zum Reaktionsgleichgewicht behauptete, die Summe **aller** Knotenkräfte sei die aufgebrachte Last. Sie ist immer null | Test schlug fehl |
| 8 | OP-6 zu weit verallgemeinert: "Mittelpunkttest und Volumenregel sind gleichwertig" -- stimmt nur bei gut aufgeloester Geometrie | Gegenprobe bei grober Voxelkante |
| 9 | Biegevergleich: abgeleitete Elementzahl ergab 20x20 statt 10x10 mm Querschnitt, sechzehnfach steifer | Zahl sprang unplausibel |
| 10 | Angenommen, ein halber Kranz breche die Momentenformel. Tut er nicht -- ebene Mengen sind exakt | Test schlug fehl |
| 11 | Auswahl Quader als achsparalleler Kasten -- nach der Drehung ins Druckkoordinatensystem nicht mehr achsparallel | beim Schreiben des Lesers aufgefallen |
| 12 | Test suchte "Filter", in der Meldung steht "Ueberhangfilter" mit kleinem f | Test schlug fehl |
| 13 | Fortschritt aus dem Gedaechtnis gemeldet, zwei von fuenf offenen Punkten genannt | **Der Nutzer hat es bemerkt** |
| 14 | Ersetzungsskript: `_zahl(` -> `zahl(` lief vor `_positive_zahl(` und machte daraus `_positivezahl(` | ruff |
| 15 | Bei `core/problem.py` zuerst den Code geschrieben, dann die Tests -- das Konzept verlangt die andere Reihenfolge | selbst bemerkt |
| 16 | Bei `design/stufen.py` **wieder** zuerst den Code geschrieben. Lehre 7 stand da schon im Dokument | selbst bemerkt, beim Nachlesen dieses Dokuments |
| 17 | Test behauptete, die Projektion liege bei beta = 64 und x = 0,45 unter 1e-3. Hergeleitet sind es 1,66e-3 | Test schlug fehl |
| 18 | Test behauptete, die Projektion bilde eta immer auf 0,5 ab. Das gilt nur für eta = 0,5 | Test schlug fehl |
| 19 | Test für ein unerreichbares Volumen nutzte V* = 2,0 -- das wird schon beim Erzeugen abgelehnt. Die eigentliche Frage (Bewegungsgrenze gegen Schranken) kam erst durch den Fehlschlag ans Licht | Test schlug fehl |
| 20 | Angenommen, `maximum_position` liefere bei einem einzigen Merkmal keine Liste. Tut es doch | Test schlug fehl |
| 21 | Checkpoint-Toleranz 0,15 geraten. Nachgemessen: MMA 0,034, OC 1,4e-13 | selbst nachgemessen |
| 22 | Angenommen, ein gleichmaessiges x = V* starte zulaessig. Die Projektion verschiebt es -- bei beta = 8 wird aus 0,35 ein Volumenanteil von 0,083 | Test schlug fehl, dahinter steckte ein echter Fehler |
| 23 | `gitter.nnode` geschrieben statt `nknoten`, ohne nachzusehen | Abbruch im Spike |
| 24 | "rund 0,12" in einen Test geschrieben statt die Formel. Es sind 0,0829 | Test schlug fehl |
| 25 | Abbruchschwelle für den Grauanteil auf 0,05 gesetzt, ohne nachzusehen, was ein fertiger Lauf erreicht. Es sind 0,10 bis 0,17 -- die Schwelle hätte nie gegriffen | beim Auswerten eines Protokolls aufgefallen |
| 26 | Konvergenzwarnung an der ausgeschoepften Bewegungsgrenze festgemacht. Fehlalarm in fuenf von sechs einwandfreien Laeufen; einzelne Randelemente springen immer | eigene Messreihe |
| 27 | Mindestgröße an einer Aufgabe gemessen, in der der Filter gar nicht bindet -- drei Messreihen ohne Aussagekraft | die Zahlen aenderten sich nicht, obwohl d_min sich verdoppelte |
| 28 | MBB-Balken zuerst gegen T1 der Quelle verglichen, die Variante ohne Fortsetzung, obwohl die Engine T3 umsetzt. Daraus wurden 13 % "Abweichung", die keine war | beim Nachlesen des Aufbaus in der Quelle |
| 29 | Die Mindestgroessen-Messreihe mit 28.800 Elementen je Fall angesetzt; Bauteildicke kostet Rechenzeit, ändert an der Messung in der Schichtebene aber nichts | Lauf wurde unvertretbar lang |
| 30 | Die Mindestgroessenmessung warf zwei verschiedene Maengel in eine Zahl: zu dünne Stege und abgesprengte Bruchstücke. Gemeldet wurden 0,375 mm bei d_min = 2 mm -- das war die Voxelkante, nicht die Stegbreite | Blick ins Dichtefeld: vier Gebiete je Schicht mit 1, 2, 7 und 730 Voxeln |
| 31 | Gmsh ohne Dimensionsoption aufgerufen: Es öffnet dann seine Oberfläche und wartet. Der Lauf hing minutenlang mit 4 % Prozessorlast | Prozessliste angesehen, statt weiter zu warten |
| 32 | Erwartet, dass Marching Cubes aus einem 0/1-Feld einen scharfen Quader macht. Es fast jede Kante ab, bei 10x8x6 um 11,3 von 480 | Test schlug fehl |
| 33 | Taubin gegen Laplace verglichen, ohne zu bemerken, dass `filter_laplacian` von trimesh das Volumen per Voreinstellung festhaelt. So gemessen aenderte Laplace 1e-13 und sah besser aus als Taubin -- der genau falsche Schluss | Laplace aenderte gar nichts, das war zu gut |
| 34 | Gleich grosse Knotenkräfte als Flaechenlast verwendet. Bei quadratischen Tetraedern tragen Eck- und Seitenmittenknoten verschiedene Anteile; gemessen wurden 2887 statt 3000 MPa | Zugversuch gegen den bekannten Modul |
| 35 | Die Querkontraktion über die Lastfläche gemittelt. Ihr Nullpunkt liegt an der gelagerten Kante, also kam genau die Hälfte heraus | 0,18 statt 0,36 ist zu glatt für einen Zufall |
| 36 | Im Steifigkeitsvergleich die Flaechenspannung vorgegeben statt der Gesamtkraft. Das geglaettete Netz hat eine kleinere Lastfläche und trug dadurch 250 statt 360 N -- verglichen wurden zwei verschiedene Lastfälle | Nachgiebigkeit fiel auf die Hälfte, das passte zu keiner Erklaerung |
| 37 | Angenommen, der groesste Innenkreis finde dünne Stellen. An einem dicken Körper tut er das nicht: L-Profil mit 3-mm-Schenkel meldet 5,05 mm | Test schlug fehl, und der Grund war interessanter als der Test |
| 38 | Der AMG-Loeser meldete eine nicht konvergierte Lösung nicht. Bei einer Iteration liefert er 10,135 statt 10,570, also 4 % daneben, kommentarlos | eigene Durchsicht nach M3 |
| 39 | `ruff` aus conda installiert statt aus PyPI -- gegen die eigene Grundregel der Umgebung. Smart App Control hat es mitten in der Durchsicht blockiert | WinError 4551 |
| 40 | `pymeshfix` (AGPL) blieb als noetiges Paket eingetragen, obwohl die Entscheidung dagegen gefallen war. Wer gepackt hätte, hätte es mitgeliefert | eigene Durchsicht |
| 41 | "Mit AMG ist der Lauf bitgenau reproduzierbar" gemessen -- die Testvorrichtung erzwingt aber `verfahren="direkt"`, der AMG lief gar nicht | der danach geschriebene Test schlug fehl |
| 42 | M4-Spike billiger gemacht: Voxelkante 0,5 -> 1,0 mm, aber `min_durchmesser_xy_mm = 3.0 * VOXEL` stehen gelassen. Damit verdoppelte sich der Filterradius auf 25,4 % der Bauteilhoehe -- in den Bereich, von dem in `befunde.md` steht, dass die Schleife dort nicht mehr konvergiert. Beide Läufe endeten an der Iterationsgrenze, der "Preis des Irrtums" kam negativ heraus | die Zahl war unmoeglich: ein negativer Preis heißt, der orthotrope Lauf hätte einen Entwurf uebersehen, der in seinem eigenen Suchraum liegt |
| 43 | `spikes/m4_anisotropie.py` unformatiert committet (a5eee8e) und im Arbeitsstand trotzdem "ruff sauber" vermerkt. ruff war zu diesem Zeitpunkt von Smart App Control blockiert, geprueft wurde nur die Syntax mit `ast.parse` | `ruff format --check` nach dem Abschalten von SAC |
| 44 | Aus dem halben Messlauf geschlossen: "Das engere beta-Raster schadet nicht, es beruhigt sogar" -- gesagt, waehrend die zweite Aufgabe noch rechnete. Sie ergab das Gegenteil: 4,4 % weichere Nachgiebigkeit, mehr Graubereich, duennere Stellen, erstmals Krümel | die zweite Aufgabe desselben Spikes, zwanzig Minuten später |
| 45 | Die Verlaufsdatei wurde immer mit "w" geoeffnet, auch beim Fortsetzen -- alle Iterationen vor dem Checkpoint waren damit weg. Ausgerechnet der Verlauf, für den die Datei da ist | **Durchsicht von aussen (GPT)**, nicht von mir und nicht von den Tests |
| 46 | Im Rueckwaertsgang des Brueckenterms standen `Bruecke^(P-1)` und sein Kehrwert direkt nebeneinander. Bei winziger, aber **positiver** Bruecke läuft `Bruecke^39` unter die kleinste normale Zahl, der Kehrwert wird unendlich -- die Bedingung `Bruecke > 0` traf weiter zu und schuetzte nicht. Unendlich mal die untergelaufene Null daneben ergab NaN mitten im Gradienten. Der Faktor kuerzt sich analytisch heraus und hätte nie einzeln dastehen dürfen | **RuntimeWarnings in einem Messlauf.** 765 Tests liefen gruen: ihre Gitter waren zu flach, um das Fenster (Bruecke unter etwa 1,25e-8) zu treffen |
| 47 | Die xi_0-Messung ausgewertet, indem ich das **Ende** der Ausgabe gelesen habe. Dort stand der Fall "mit Brücken", der den Effekt nicht zeigt; daraufhin gesagt, die xi_0-Fortsetzung brauche es nicht. Der Fall "ohne Brücken" weiter oben zeigt ihn deutlich: 62,3 % steigende Graupaare, Zwischendichte 0,164 unten gegen 0,666 oben. Dazu kam, dass gerade der entlastende Fall mit dem NaN-Gradienten aus Fehler 46 gerechnet war -- die Zahl, auf die ich mich stuetzte, war die unzuverlaessigste der ganzen Messung | eigene Durchsicht beim Nachlesen der vollen Datei, wenige Minuten nach der Aussage. **Wiederholung von Fehler 44** |
| 48 | Nach der Korrektur von Fehler 46 gesagt, der NaN sei weg -- er war es nicht. Dieselbe Fehlerklasse stand zwei Zeilen weiter noch zweimal da, und meine Begruendung, warum *jene* Stelle sicher sei, war falsch gerechnet: Geprueft hatte ich, ob der Nenner exakt null wird; ueberlaufen tut die Division aber schon, sobald er unter die kleinste **normale** Zahl fällt. Beim Umbau dann der nächste Fehlschluss: auf den größten Term normiert, obwohl die Terme `1 - rho` negativ sein können -- die gedruckte Dichte darf 1 um sqrt(eps)/2 ueberschiessen. Ein winziger positiver Teiler blies die negativen Terme auf, bis ihre vierzigste Potenz ueberlief. Normiert wird auf den größten **Betrag** | der nächste Messlauf warnte wieder, eine Zeile höher; der zweite Fehlschluss fiel im eigenen Suchskript auf, das daraufhin 27 statt 2 Treffer meldete |
| 49 | Im Kettentest `sqrt(eps)/2` als Schranke für die Bewegung beim Nachfiltern behauptet -- **obwohl ich genau diese Schranke im Mustertest schon einmal als falsch erkannt und durch den Fixpunkt ersetzt hatte**. Sie gilt nur für die erste ungestützte Schicht; danach geht der Rest einer Schicht als Stuetzwert in die nächste ein und waechst in einen Fixpunkt (0,0319 bei fuenf wirksamen Stützen). Gehalten hat die Behauptung nur, weil das Gitter dort vier Schichten hoch ist. Die Schranke stand damit zweimal im Code, einmal richtig hergeleitet und einmal falsch behauptet -- und war selbst nirgends geprueft | eine Messung mit 50 Schichten: Bewegung 1,2e-2 gegen die behauptete Schranke 5,0e-3 |
| 50 | Beim MBB-Vergleich gemessen, wie viel Material der Filter je Baurichtung wegnimmt (N 19,6 %, E 4,3 %), und daraus geschlossen, E muesse billig sein -- als **Bestaetigung** meiner Begruendung ausgegeben. Die Gegenprobe widerlegt den Schluss: In N nimmt der Filter 19,6 Prozent weg und die Nachgiebigkeit wird 25-mal schlechter, in E 4,3 Prozent und sie wird 1,22-mal schlechter. Der Materialanteil ist kein Mass für die Nachgiebigkeitskosten -- es kommt darauf an, **wo** das Material fehlt | die nächste Messung derselben Reihe, zehn Minuten später |
| 51 | **Der Ueberhangfilter hielt jedes CAD-Bauteil für schwebend.** `baue_gitter` legt rings um das Bauteil eine Randlage, auch darunter; der Filter nahm aber Gitterschicht 0 als Bett. Die unterste echte Schicht bekam damit eine Stuetzschicht aus Nullen, `smin(rho, 0)` ergab 0,005, und alles darüber erbte den Rest. Am Testteil blieben von 40 Prozent Zielvolumen **7** uebrig, und das Ziel war bei keinem gleichmaessigen Entwurf erreichbar -- selbst bei x = 0,99 nur 16 Prozent. Jeder Lauf auf echter Geometrie seit dem 10.10. war damit falsch | der M5-Abnahmefall. **Keiner der 780 Tests**: Alle Filtertests und Spikes bauen ihr Gitter direkt, dort fuellt das Bauteil die Schicht 0. Die Luecke lag nicht im Filter, sondern zwischen zwei Bausteinen, die jeder für sich geprueft waren |
| 52 | `sqrt(eps)/2` zum **dritten** Mal an einem Tag als Zahl hingeschrieben, diesmal in den neuen Tests zur Bettschicht -- obwohl ich dieselbe Naeherung am Morgen in `test_kette_mit_filter.py` korrigiert und eigens eine Hilfsdatei dafür angelegt hatte. Richtig sind 0,004975 für die erste getragene Schicht und 0,008720 für die zweite | die beiden eigenen neuen Tests, beim ersten Lauf |
| 53 | Der Brückenterm nahm ein **schwebendes** geschuetztes Element als tragfaehigen Anker. Das Konzept definiert `Anker = smin(rho, Stuetz)`; der Code setzte danach `fest -> 1`, und damit verankerte der untere Rand eines Schraubenlochs, unter dem nichts stand, eine Bruecke von genau 10 mm -- 60 Elemente, 217,7 mm^2. Anker und Bruecke liegen in derselben Schicht und werden im selben Zug gedruckt; woran die Bruecke hängt, muss zu diesem Zeitpunkt schon tragen | die Netzprüfung am M5-Abnahmefall, und zwar erst, nachdem drei Messfehler in ihr selbst behoben waren |
| 54 | Für die Nachmessung der Mindestgröße `d_min = 4,0 mm` bei 1,0 mm Voxelkante gewaehlt, um die Faustregel `h <= d_min/3` zu erfüllen -- und **nicht nachgerechnet, was daraus für den Filterradius folgt**: `R_xy = 4,0/0,59 = 6,78 mm` auf einem 24 mm breiten Balken, also 28 Prozent. Alle vier Läufe pendelten, die Messung war unbrauchbar. Dasselbe Muster wie Fehler 42, nur anders herum: damals die Voxelkante geändert und den Durchmesser stehen gelassen, diesmal den Durchmesser gewaehlt und den Radius nicht gerechnet. In `befunde.md` steht ausserdem ausdrücklich, dass es **keine** einfache Prozentregel gibt -- und ich habe nach einer gegriffen | die Pendel-Warnung in allen vier Laeufen, und ein Grauanteil von 23 Prozent statt der sonst ueblichen 5 |
| 55 | Den Ueberhangfilter für den Vergleichsfall über einen **Überhangwinkel von 89 Grad** abschalten wollen, in der Annahme, dann sei jede Lage gestützt und der Filter wirkungslos. Falsch: Bei 89 Grad ist der Stuetzbereich riesig, Q wird aus hunderten Versaetzen geeicht, und es kam `c = 31.821.785` statt 113 heraus. 89 Grad ist keine Abschaltung, sondern ein anderer Filter. Eine Stufe schaltet man ab, indem man sie **weglaesst** | die Zahl war unmoeglich -- 280.000-fache Nachgiebigkeit |
| 56 | Dem Bericht die **falsche Messung** übergeben: `duenne_stellen` meint `DuenneStelle` aus `finde_duenne_stellen` (morphologische Öffnung am Netz), ich habe `Merkmal` aus der Voxelmessung übergeben. Es lief fehlerfrei durch, weil beide Typen `schicht`, `ort_mm` und `flaeche_mm2` heissen -- und war trotzdem die andere Größe: Die Voxelmessung gibt die Größe eines Merkmals, die Netzmessung findet eine dünne Stelle **an** einem dicken Körper. Genau so sehen Optimierungsergebnisse aus: dünne Streben an dicken Knoten, alles ein Zusammenhangsgebiet | **kein Test** -- beim Nachlesen, was der Bericht in dieser Zeile behauptet ('über die morphologische Öffnung gefunden') |
| 57 | Die morphologische Öffnung mit `join_style="mitre"` gerechnet. Damit entfernt die Erosion Punkte, die **weiter vom Rand weg sind als der Erosionshalbmesser** -- am Testteil 3,219 mm bei einem Halbmesser von 2,997 mm. Runde Ecken sind keine Einstellung, sondern die Definition: Die Erosion ist die Menge der Mittelpunkte aller Scheiben mit Halbmesser R im Körper, und an einer einspringenden Ecke ist ihr Rand ein Kreisbogen. Gewaehlt worden war `mitre`, damit an einer ausreichend dicken Wand nichts stehen bleibt -- das Ziel war richtig, das Mittel falsch: Der Eckenrest ist richtig und `(1-pi/4)*R^2` gross, also die hergeleitete Schranke, die damals gefehlt hat | der erste Lauf am echten Teil: ein Rest der Öffnung enthielt eine **ganze Scheibe**, was unmoeglich ist |
| 58 | Im Bericht eine **absolute Anzahl** gemeldet, die mit der Zahl der Schnitte waechst: 932 zu dünne Stellen bei 0,2 mm Schichthöhe, 177 bei 1,0 mm, 85 bei 2,0 mm -- dieselbe Geometrie. Dazu "kleinster Durchmesser 1,727 mm" neben "gefordert 6,000 mm" ohne die Verteilung (Median 22,758 mm, 169 von 178 Merkmalen über der Vorgabe) | beim Nachmessen derselben Geometrie mit anderer Schichthöhe |
| 59 | Das Iterationsbudget an **falsch bemassten** Aufgaben gemessen: Filterradius 17 bis 51 Prozent der kleinsten Kante in der Schichtebene, bei einer dokumentierten Grenze von etwa 17 Prozent. Gemessen wurde damit die bekannte Ueberlastung des Filters, und ich habe sie für ein Problem des Budgets gehalten -- Nachlauf 0,19 bis 0,62 Prozent je zehn Iterationen gegen 0,006 bis 0,024 Prozent bei bemassten Aufgaben, also Faktor zehn bis hundert. Daraus folgte ein Vorschlag an den Nutzer, den beta-Fahrplan zu messen -- eine Messung, die seit dem 06.10. im Verzeichnis liegt und das Gegenteil sagt. Genau Fehler 54 noch einmal, und Lehre 31 nennt ihn wortwoertlich | beim Lesen des alten Befundes, bevor ich die Messung wiederholt habe; kein Test konnte das finden |
| 60 | Eine Verlangsamung der Testsuite (424 auf 683 s) der neuen Festigkeitspruefung zugeschrieben, **ohne zu messen, wo die Zeit hingeht** -- dem Nutzer geschrieben "deine Läufe zahlen sie mit" und eine Optimierung gebaut. `--durations=20` zeigt in den zwanzig langsamsten Tests keinen einzigen der Festigkeit; die Ursache war ein Spiel auf derselben Maschine (6,9 GB, 12 668 s CPU). Die Begruendung der Optimierung war zusaetzlich falsch: Die Voreinstellung der Datenklasse `Streuung` ist null, das ausgelieferte Profil hat aber `G13: 0,3`. Gemessener Gewinn: keiner (683 gegen 695 s). Die echten Kosten der Prüfung: 4,4 Iterationen, also 3,1 Prozent eines Laufs | die eigene Regel "ohne Vorher-Nachher-Zahl keine Optimierung" -- sie hat die wirkungslose Änderung aus dem Code gehalten, die falsche Ursache aber erst `--durations` |

### Was ich daraus mitnehme

1. **Eine Zahl, die gut aussieht, ist noch kein Ergebnis.** Fehler 4 hätte ich
   fast weitergegeben. Jede Messung braucht eine Probe, die **unabhaengig** von
   dem ist, was gemessen wird: echtes Residuum statt Loesermeldung,
   Gleichgewicht statt Konvergenzmeldung.
2. **Behauptungen in Tests herleiten, nicht annehmen.** Fehler 7 und 10 waren
   beide Tests, die etwas Falsches behaupteten. Ein Test, der eine Physikaussage
   trifft, braucht die Herleitung im Kommentar -- dann fällt sie beim
   Hinschreiben auf.
3. **Abgeleitete Groessen müssen aufgehen.** Fehler 9: Wenn eine Elementzahl
   aus einer Kantenlänge folgt, prüfen, dass die Abmessung stimmt. Sonst
   rechnet man unbemerkt ein anderes Bauteil.
4. **Nicht verallgemeinern, was in drei Faellen gemessen wurde.** Fehler 8.
   Besser: den Geltungsbereich benennen und den Gegenfall suchen.
5. **Nichts voraussetzen, was die Umgebung mitbringt.** Fehler 3: kein
   `CONDA_PREFIX`, kein aktiviertes conda, kein Suchpfad. Das gilt doppelt,
   weil das Programm später gepackt weitergegeben werden soll.
6. **Fortschritt aus diesem Dokument melden, nicht aus dem Kopf.** Fehler 13.
7. **Tests zuerst.** Fehler 15 -- und Fehler 16, derselbe Fehler noch einmal,
   obwohl die Lehre schon hier stand. Das Aufschreiben allein reicht
   offenbar nicht; der Blick ins Dokument muss **vor** dem ersten Schreiben
   passieren, nicht erst bei der Meldung.
8. **Keine Zahl in einen Test schreiben, die ich nicht hergeleitet habe.**
   Fehler 17, 18, 21 und 24 sind alle derselbe Griff: eine Schranke oder einen
   Erwartungswert geschätzt, statt die Formel hinzuschreiben. Seitdem steht
   in jedem solchen Test die Rechnung, und der Test vergleicht gegen sie.
9. **Ein fehlgeschlagener Test kann auf etwas Groesseres zeigen.** Fehler 19
   und 22 sahen nach Testfehlern aus; dahinter steckte beide Male eine
   Entscheidung, die noch nicht getroffen war (Bewegungsgrenze gegen
   Schranken) oder schlicht falsch war (Startwert).
10. **Attributnamen nachsehen, nicht raten.** Fehler 23.
11. **Eine Schwelle, die nie greift, ist keine Schwelle.** Fehler 25 und 26.
    Beide Male war die Zahl plausibel gewaehlt und praktisch unbrauchbar. Jede
    Schwelle einmal gegen echte Läufe halten: Greift sie, wenn sie soll, und
    schweigt sie, wenn sie soll?
12. **Vor einer Messreihe prüfen, ob die Aufgabe die Frage überhaupt
    beantworten kann.** Fehler 27: drei Tabellen gerechnet, in denen die
    gesuchte Größe gar nicht begrenzend war. Eine Vorueberlegung -- welcher
    Wert müsste sich ändern, wenn die Vermutung stimmt? -- hätte das
    vorher gezeigt.
13. **Beim Vergleich mit Literatur zuerst klaeren, welche Variante die eigene
    ist.** Fehler 28. Eine Stunde Fehlersuche an einer Abweichung, die aus dem
    Vergleich mit der falschen Zeile der Tabelle kam.
14. **Eine auffaellige Messzahl im Rohmaterial nachsehen, bevor man sie
    deutet.** Fehler 30. Die 0,375 mm sahen nach einem Versagen des Filters
    aus. Ein Blick auf die Zusammenhangsgebiete und die Dichtewerte ringsum
    zeigte in zwei Minuten, dass die Messung selbst das Problem war.
15. **Voreinstellungen fremder Bibliotheken nachlesen, bevor man mit ihnen
    vergleicht.** Fehler 33 war der gefaehrlichste des ganzen Projekts: Die
    Messung hätte zu dem Schluss gefuehrt, dass Laplace besser ist als
    Taubin, also genau zum Gegenteil der Wahrheit -- und sie hätte plausibel
    ausgesehen. Auffaellig war nur, dass Laplace **gar nichts** aenderte.
16. **Zwei Modelle vergleicht man bei gleicher Last, nicht bei gleicher
    Randbedingung.** Fehler 36. Dieselbe Flaechenspannung auf verschieden
    grossen Flächen sind verschiedene Lastfälle.
17. **Wenn ein Test fehlschlaegt, erst fragen, ob die Erwartung stimmt.**
    Fehler 32, 35 und 37 waren alle keine Fehler im Code. Bei Fehler 37 war
    der Grund sogar wichtiger als der Test: Die Vorschrift des Konzepts
    findet einen ganzen Fehlertyp nicht.
18. **Pruefen, ob die Messung den gemeinten Weg überhaupt nimmt.** Fehler
    41. Eine Messung, die am Pruefgegenstand vorbeilaeuft, sieht genauso aus
    wie eine bestandene. Hilfsmittel aus Tests bringen Voreinstellungen mit
    (hier `verfahren="direkt"`), die der Messung die Grundlage entziehen.
20. **Beim Vereinfachen einer Messung prüfen, was mitskaliert.** Fehler 42.
    Verkleinert wurde die Aufloesung, mitgewandert ist eine Druckervorgabe --
    und damit ein Verhältnis, von dem die Konvergenz abhaengt. Was in
    Millimetern gegeben ist, darf nicht an der Rechenaufloesung haengen; und
    eine Kennzahl, die über Gelingen oder Scheitern entscheidet, gehört in
    den Kopf der Ausgabe, nicht in eine Fussnote. Der Spike prueft das jetzt
    selbst und bricht mit "UNGUELTIG" ab, statt eine Zahl anzubieten.
22. **Einen Messlauf nicht halb auswerten.** Fehler 44. Die kleine Aufgabe
    sagte, der schnellere Fahrplan sei der beste von allen; die größere
    sagte, er sei der schlechteste. Dass der Spike zwei Aufgaben rechnet, war
    genau dafür gebaut -- und dann habe ich nach der ersten geschlossen. Ein
    Zwischenstand darf Zahlen nennen, aber keine Folgerung.

23. **`tail` ist kein Auswerten.** Fehler 47, und damit Fehler 44 zum zweiten
    Mal -- dieselbe Lehre hat beim ersten Mal offenbar nicht gegriffen, weil
    sie als "nicht zu frueh schliessen" gemerkt war. Der Kern ist aber nicht
    der Zeitpunkt, sondern die **Vollstaendigkeit**: ein Spike, der zwei
    Faelle rechnet, hat zwei Ergebnisse, und wer eines davon sieht, hat keines.
    Konkret: bei einer Messung mit mehreren Faellen die Ausgabe von **oben**
    lesen und jeden Fall einzeln hinschreiben, bevor irgendeine Folgerung
    fällt.

31. **Einen Parameter nie nach einer Regel allein wählen.** Fehler 54.
    `d_min` musste die Faustregel erfüllen -- und bestimmt gleichzeitig
    den Filterradius, für den eine **andere** Einschraenkung gilt. Wer
    nur die eine prueft, erfuellt sie und verletzt die andere. Beim
    Festlegen eines Parameters also aufschreiben, welche Groessen von ihm
    abhaengen, und jede gegen ihre eigene Schranke halten. Und: Wenn im
    eigenen Befund steht, dass es keine einfache Regel gibt, dann nicht
    nach einer greifen.

32. **Eine Stufe schaltet man ab, indem man sie weglaesst.** Fehler 55.
    Einen Parameter auf einen Extremwert zu stellen sieht nach Abschalten
    aus und ist es nicht -- bei 89 Grad wurde aus dem Filter ein anderer
    Filter, nicht gar keiner. Wenn ein Vergleich die Wirkung **einer**
    Stufe messen soll, baue die Kette zweimal und lass die Stufe einmal
    weg. Derselbe Codeweg, eine Stufe Unterschied.

43. **Eine Aussage, die an zwei Orten steht, muss an einem erzeugt
    werden -- Pflegen reicht nicht.** `tests/test_dokumente.py` ist
    entstanden, weil der Satz "welcher Nachweis fehlt noch" in `cli.py` und
    im README auseinandergelaufen war, zweimal. Der Test hat den Stand der
    Meilensteine abgesichert, die **Luecke** aber nur darauf geprueft, dass
    sie keine Meilensteinnummer nennt. Am 18.10. ist sie zum dritten Mal
    veraltet: Die Festigkeit auf dem Tetraedernetz war gebaut, und beide
    Dokumente behaupteten weiter, sie fehle.

    Beim Nachsehen kam ein **vierter** Fall heraus, der seit M6 falsch
    stand: Das README schrieb "Die Festigkeit wird geprueft, aber nicht
    optimiert. Die Bedingung in der Schleife fehlt noch" -- zu diesem
    Zeitpunkt lief sie seit drei Tagen, samt Verwerfen unerfuellbarer
    Läufe und Nachrechnung des Volumens.

    Dass ich beim Berichtigen einer veralteten Stelle eine zweite fand, ist
    kein Zufall: Prosa veraltet still. Eine Zahl, die nicht mehr stimmt,
    fällt beim nächsten Messen auf; ein Satz, der nicht mehr stimmt,
    fällt nur auf, wenn ihn jemand liest.

    **Die Abhilfe ist nicht mehr Sorgfalt, sondern eine Quelle.** Das README
    zitiert den Satz jetzt wortgleich aus `FEHLT_NOCH`, und ein Test
    vergleicht beide Zeichen für Zeichen. Wer eine Aussage dupliziert,
    schuldet dem nächsten Leser entweder einen Verweis oder einen Test --
    das ist Lektion 27 (eine Herleitung an **eine** Stelle), angewandt auf
    Statusaussagen.

42. **Ein Skript, das Code ersetzt, prueft nach, was es nicht anfassen
    wollte.** Beim Streichen des 10-Prozent-Bands habe ich dreimal
    hintereinander Schaden angerichtet, und keiner davon hätte eine
    Fehlermeldung erzeugt:

    * Ein Schnitt "von `def rangfolge(` bis zur nächsten Marke" nahm auch
      `bewerte_festigkeit`, `stuetzbedarf` und `bettflaeche_mm2` mit -- sie
      lagen dazwischen. Gemerkt habe ich es erst, weil `ruff` hinterher drei
      undefinierte Namen meldete.
    * Beim zweiten Mal habe ich **dasselbe kaputte Skript noch einmal
      ausgefuehrt**, nachdem ich den ersten Schaden zurueckgesetzt hatte.
    * Ein Dateipfad in Backticks wurde von bash als Befehlsersetzung
      ausgefuehrt und hinterliess "siehe ." samt einem falsch stehenden
      Anfuehrungszeichen mitten im Docstring.

    Zwei Regeln, die daraus folgen. **Erstens:** Eine Funktion wird über
    ihre **eigene** Grenze bestimmt (bis zur nächsten Definition), nicht
    über eine Marke irgendwo weiter unten -- was dazwischenliegt, kennt man
    nicht. **Zweitens:** Am Ende des Skripts steht eine Liste dessen, was
    noch da sein muss, und eine Zusicherung darauf. Beides kostet fuenf
    Zeilen; der Schaden kostete zwei Durchgaenge und wäre ohne das
    nachtraegliche `grep` in einen Commit gewandert.

    Und zur dritten Zeile: Das ist dieselbe Ursache wie in der Notiz zu
    Heredocs. **Laengere Texte und Patches gehören in eine Datei**, nicht in
    eine Befehlszeile -- Backticks, Anfuehrungszeichen und
    Rueckwaertsschraegstriche werden dort zweimal gelesen.

    **Dieselbe Falle ist mir danach noch zweimal zugeschnappt**, beide Male
    mit einem Dateipfad in Backticks, beide Male in einem `python -c` mit
    deutschem Text: einmal im Docstring der Kommandozeile ("siehe ."),
    einmal in einer Verbesserungszeile ("der Adapter ist da ()"). Bash führt
    den Inhalt der Backticks als Befehl aus und setzt das Ergebnis ein -- bei
    einem Pfad also nichts. Der Text bleibt grammatisch heil und fällt nur
    auf, wenn man ihn danach liest.

    **Die Regel ist damit nicht "vorsichtig sein", sondern: Text mit
    Markdown-Auszeichnung geht über eine Datei, nie über `python -c`.**
    Dreimal dieselbe Ursache heißt, dass die Vorsicht nicht trägt.

41. **Die Reihenfolge kann stimmen und der Abstand trotzdem nichts
    bedeuten.** Die Kurzrechnung von M7 waehlte dreimal von dreimal die
    richtige Ausrichtung -- und gab dabei Abstaende von 2,4 bis 9,5 an, wo
    nach der Optimierung 1,004 bis 1,8 herauskamen. Bei einem Teil: 244
    Prozent gemeldet, 0,39 Prozent gemessen.

    Eine Größe, die **ordnet**, ist deshalb noch keine, die **misst**. Wer
    auf ihren Abstand eine Schwelle setzt -- hier das 10-Prozent-Band --,
    baut eine Entscheidung auf eine Zahl, die er nicht geprueft hat. Die
    Prüfung ist dieselbe wie in Lektion 39, nur eine Stufe später: Dort
    ging es darum, ob die Suchvariable das Ziel bewegt; hier darum, ob der
    Kennwert die Größe abbildet, auf die es ankommt. **Trefferquote
    beantwortet das nicht** -- sie war hier 100 Prozent, und das Band ist
    trotzdem untauglich.

40. **Ein Kostenmodell gilt nur in seinem Messbereich.** Ich hatte die
    Rechenzeit je Element an 2 250, 5 808 und 11 532 Elementen gemessen --
    0,198, 0,162 und 0,173 ms, also scheinbar konstant -- und daraus die
    Kosten für 58 000 Elemente hochgerechnet. Gemessen sind dort 0,230 bis
    0,335 ms; der Durchgang kostete 5,2 statt der geschätzten 3,6 Stunden.

    Drei Punkte, die flach aussehen, sind kein Beleg für Linearitaet,
    sondern für einen zu kleinen Messbereich -- der Loeser waechst
    schneller als linear, über Faktor fuenf sieht man es nur nicht. Das war
    die **dritte** zu niedrige Schaetzung in Folge (78 bis 131 min, dann
    2,7 h, dann 3,6 h). Die beiden davor kamen daher, dass ich mit einer
    angenommenen Teilegroesse statt mit den gebauten Teilen gerechnet hatte;
    diese kommt daher, dass ich über den Messbereich hinaus extrapoliert
    habe. **Wer eine Laufzeit nennt, nennt dazu, woran sie gemessen ist.**

39. **Eine Suche braucht ein Ziel, das die Suchvariable bewegen kann.**
    Die Volumen-Nachrechnung sucht ein Volumen, bei dem die Festigkeit
    haelt. Mein erster Entwurf nahm als Ziel `max(Nachweisindex, G)`, weil
    das Konzept zwei Ausloeser nennt -- und das war falsch, nicht knapp,
    sondern grundsaetzlich: `G` rechnet am grauen Feld mit `rho^(q-p)` und
    der Exponent ist negativ, also kann mehr Material `G` **anheben**.
    Gemessen am Kragarm bei 80 N stieg `G` von 1,073 auf 1,119, waehrend
    der Nachweis bei 0,85 blieb. Das Programm hätte drei Durchläufe
    verbraucht und dann "haelt nicht" gemeldet -- für ein Bauteil, das
    haelt.

    Die Prüfung, die ich nicht gemacht habe, ist eine Zeile: **Bewegt sich
    die Zielgröße monoton mit der Suchvariablen?** Steht das nicht fest,
    ist es kein Suchziel, sondern hoechstens eine Auskunft. Dasselbe gilt
    für jede Schrittweitenformel: Sie unterstellt, dass ihre Eingangsgroesse
    ein Mass für den Abstand zum Ziel ist. Ein zerstoerter Entwurf (Index
    14,655 statt 1,224) verletzt diese Unterstellung, und die Formel rechnete
    auf das Dreifache des Entwurfsraums.

    **Und: Zwei Aussagen desselben Programms dürfen sich nicht
    widersprechen.** Die Nachrechnung meldete "mehr Material, als der
    Entwurfsraum hergibt", nachdem ihre eigene Vorabpruefung festgestellt
    hatte, dass der volle Raum haelt. Beide Stellen waren einzeln
    verteidigbar; zusammen ergaben sie Unsinn. Wo ein Programm eine Grenze
    kennt, muss jede Meldung daran gemessen sein.

38. **Eine Lehre, in die man dreimal zurueckfaellt, ist keine Lehre, sondern
    eine fehlende Prüfung.** Fehler 61, und wortwoertlich derselbe wie 54 und
    59. Lektion 35 endet mit dem Satz: "Vor jeder Messreihe gehört deshalb
    eine Zeile dazu, die die Bemassung der Aufgabe gegen die bekannten
    Grenzen stellt." Ich habe sie geschrieben, und beim nächsten Mal wieder
    nicht gemacht -- weil die Testaufgabe schon dalag und "klein und schnell"
    aussah.

    Der Unterschied zu einer Lehre, die trägt: Die Bemassungsregeln sind
    **ausrechenbar**. `h <= d_min/3` und `R_xy = 1,707 * d_min <= 0,17 * Hoehe`
    sind zwei Zeilen Code, kein Erinnerungsvermoegen. Was dreimal vergessen
    wurde, gehört in eine Funktion, die es von selbst meldet -- siehe die
    Verbesserung "Bemassung einer Messaufgabe maschinell prüfen".

    **Eine Gesamtzeit ist kein Preis, wenn die Läufe verschieden lang
    sind.** In der Durchsicht nach M6 wollte ich wissen, was die
    Festigkeitsbedingung einen Lauf kostet, und bekam dreimal eine Antwort,
    die nicht sein kann -- die Bedingung sei **schneller**:

    1. Gesamtzeiten verglichen; die beiden Läufe brachen aber an
       verschiedenen Punkten ab. Durch die Iterationszahl geteilt waren es
       immer noch minus 11 Prozent.
    2. Gemessen hatte ich den **ersten** Lauf des Prozesses gegen den
       zweiten. Ein Aufwaermlauf kostet hier 545 ms je Iteration gegen 464 ms
       warm, also 17 Prozent -- mehr als der gesuchte Effekt.
    3. Erst mit Vorlauf **und** in beiden Reihenfolgen gemessen stand das
       Vorzeichen fest: plus 3,0 Prozent bei 2250 Elementen, die beiden
       Reihenfolgen 0,5 Prozent auseinander. Dass beide dasselbe Vorzeichen
       geben, ist der eigentliche Beleg -- eine einzelne hätte den
       Aufwaermeffekt wieder mitgemessen.
    4. **Ein vierter, den erst der Helfer gefunden hat.** Für 5808 Elemente
       hatte ich "plus 36 Prozent" notiert und veroeffentlicht -- aus einer
       **einzigen** Reihenfolge. `_messung` meldete denselben Fall als
       strittig.
    5. **Und ein fuenfter, diesmal im Helfer.** Fuenf gleiche Läufe bei 5808
       Elementen: 1368,7 -- 1111,9 -- 930,8 -- 946,1 -- 944,6 ms je Iteration.
       Der Prozess läuft sich erst ab dem **dritten** Durchgang ein; der
       Helfer verwarf nur einen Vorlauf. Seither läuft er vor, bis sich zwei
       Runden auf 5 Prozent gleichen. Damit kommt plus **35,4** Prozent
       heraus, Reihenfolgen 1,6 bis 2,7 Prozent auseinander.

    **Die Zahl aus Anlauf 3 war also richtig, ihr Beleg nicht**, und das ist
    der unangenehmste Teil der Geschichte. Die drei Fehlmessungen davor hatten
    ein *unmoegliches* Vorzeichen und fielen deshalb auf. Diese hatte ein
    plausibles, traf sogar auf ein halbes Prozent genau, und kam trotzdem aus
    einem Aufbau, der nichts belegte. **Eine unbelegte Zahl ist manchmal
    richtig; dann lernt man aus ihr gar nichts, und beim nächsten Mal ist sie
    falsch.** Dazwischen stand sie einen halben Tag lang als "Rauschen" in den
    Dokumenten -- eine Ueberkorrektur, die genauso unbelegt war wie die Zahl
    selbst.

    Die Lehre ist nicht "mehr messen", sondern: Ein Ergebnis, das physikalisch
    nicht sein kann, ist ein Befund über den **Aufbau**. Bei zusaetzlicher
    Arbeit je Iteration kann nichts schneller werden; also war dreimal die
    Messung falsch und nie der Code. Wer das Vorzeichen für möglich haelt,
    sucht am falschen Ende.

    **Und eine Zeitangabe wird abgelesen, nicht geschätzt.** Im selben
    Durchgang habe ich die Laufzeit eines haengenden Prozesses dreimal
    berichtet ("25 Minuten", "über eine Stunde") -- gemessen waren es 17.
    Geschaetzt hatte ich sie an der Zahl der Arbeitsschritte seitdem, und die
    sagt über die Uhr nichts. Eine Zahl, die in einen Befund oder an den
    Nutzer geht, kommt aus einer Messung; sonst steht da keine Zahl.

37. **Bevor du eine Ursache annimmst, frage, wo die Zeit hingeht.**
    Fehler 60. Eine Verlangsamung hat immer eine naheliegende Erklaerung --
    naemlich das, was man zuletzt gebaut hat. `pytest --durations` oder eine
    Messung je Abschnitt kostet einen Lauf und beantwortet die Frage; eine
    Vermutung kostet eine Optimierung, die nichts bringt, und im schlimmeren
    Fall eine falsche Aussage an den Nutzer über die Kosten seines
    Programms. Dasselbe gilt für jede Zahl, die sich veraendert hat: Erst
    **wo**, dann **warum**.

    Und: Eine gleichmäßige Verschlechterung über die ganze Suite kommt
    selten aus einer einzelnen neuen Stelle. Dann lohnt der Blick auf die
    Maschine, bevor man den Code verdaechtigt.

36. **Zwei Messungen, die sich widersprechen, sind ein Grund, beide
    Aufbauten zu prüfen -- nicht die neuere zu glauben.** Fehler 59. Meine
    frische Messung sagte "nicht auskonvergiert", ein Befund vom 06.10. sagte
    das Gegenteil mit klaren Zahlen. Die neuere war falsch, weil ihre
    Aufgaben falsch bemasst waren. Haette ich sie geglaubt, wäre eine
    Messung wiederholt worden, die im Verzeichnis lag, und am Ende
    vielleicht eine Konstante geändert worden, die richtig war.
    **Der Reflex muss sein: erst im eigenen Befundverzeichnis nachsehen, ob
    die Frage schon beantwortet ist**, und bei Widerspruch die Aufbauten
    vergleichen, nicht die Daten.

35. **Wenn eine Messung eine Aussage über das Programm machen soll, muss
    ihre Aufgabe im gueltigen Bereich liegen.** Fehler 59, dieselbe Klasse
    wie 42 und 54. Ich habe drei kleine Quader gewaehlt, ohne nachzurechnen,
    dass der Filterradius darin 17 bis 51 Prozent der kleinsten Kante
    einnimmt -- weit jenseits der eigenen dokumentierten Grenze von 17
    Prozent. Was ich dann gemessen habe, war der Filter am Anschlag und
    nicht die Frage, die ich gestellt hatte. Vor jeder Messreihe gehört
    deshalb eine Zeile dazu, die die Bemassung der Aufgabe gegen die
    bekannten Grenzen stellt.

    **Und gleich noch ein Rueckfall, im ersten Entwurf dieser Lehre:** Dort
    stand, eine Warnung des Programms hätte zwei der drei Aufgaben
    gefangen. Das wäre genau die Regel "bis x Prozent geht es", von der der
    eigene Befund vom 05.10. sagt, dass es sie **nicht** gibt -- bei
    Volumenanteil 0,15 scheitern schon 10 Prozent, bei 0,35 trägt 17
    Prozent. Lehre 31 nennt das wortwoertlich: "Wenn im eigenen Befund
    steht, dass es keine einfache Regel gibt, dann nicht nach einer
    greifen." Richtig ist deshalb nicht eine Warnung mit Schwelle, sondern
    das Verhältnis als **Auskunft** im Bericht -- so wie die ungestützte
    Fläche dort als Auskunft steht und nicht als Urteil. Geurteilt wird am
    Ergebnis, und das tut `pruefe_konvergenz` schon.

34. **Prüfe eine Rechnung gegen eine Eigenschaft, die unabhaengig von der
    Gestalt gelten muss -- nicht nur gegen Beispiele.** Fehler 57. Alle
    Tests der Öffnung prueften Streifen und L-Profile, und genau dort
    verdeckt der falsche Eckenstil sich selbst. Was den Fehler gefunden
    hat, war der Satz: Kein Rest einer Öffnung kann eine ganze Scheibe
    enthalten. Solche Saetze sind die besseren Tests, weil sie für jede
    Eingabe gelten -- und weil man sie hinschreiben kann, ohne die
    richtige Antwort vorher zu kennen. Dazu gehört der zweite Teil:
    **gegen geschlossene Lösungen rechnen**, wo es sie gibt. Die Ecke
    eines Rechtecks lässt `(1-pi/4)*R^2` stehen; das kann man ausrechnen,
    statt es zu messen und zu glauben.

35. **Eine Zahl, die sich mit der Abtastung ändert, ist keine Aussage
    über das Bauteil.** Fehler 58. 932 Meldungen bei 0,2 mm und 85 bei
    2,0 mm Schichthöhe -- dieselbe Geometrie. Vor dem Melden einer
    Kennzahl die Frage stellen: Was passiert mit ihr, wenn ich die
    Aufloesung verdopple? Bleibt sie gleich, ist sie eine Eigenschaft des
    Bauteils; waechst sie mit, ist sie eine des Verfahrens. Und ein
    Einzelwert ohne Verteilung ist derselbe Fehler in anderer Gestalt: Er
    laedt zu einem Schluss ein, den die restlichen Werte nicht tragen.

33. **Gleiche Feldnamen sind kein Beleg für dieselbe Bedeutung.** Fehler 56.
    Zwei Datentypen mit `schicht`, `ort_mm` und `flaeche_mm2` passen
    syntaktisch in dieselbe Schnittstelle und messen trotzdem Verschiedenes.
    Ein Durchlauf ohne Ausnahme belegt nicht, dass das Richtige gerechnet
    wurde -- bei entenartigen Typen belegt er gar nichts. Was eine
    Schnittstelle **bedeutet**, steht im Docstring und in der
    Beschriftung der Ausgabe; beides lesen, bevor man etwas hineingibt.
    Die Beschriftung hat den Fehler gefunden, nicht der Typ.

29. **Bausteine, die jeder für sich geprueft sind, sind nicht
    zusammen geprueft.** Fehler 51 -- der schwerste des Tages. Der
    Ueberhangfilter war bitgenau gegen eine fremde Umsetzung geprueft,
    das Gitter war geprueft, die Voxelisierung war geprueft. Falsch war,
    was keiner von beiden gehoerte: dass die Randlage des einen die
    Bettschicht des anderen verschiebt. Solche Fehler findet kein
    Einheitentest, sondern nur ein Lauf durch die **ganze** Kette auf
    Eingaben, wie sie wirklich vorkommen. Deshalb war der Abnahmefall
    mit echter CAD-Geometrie seinen Preis wert, und deshalb gehört so
    einer in jede Version.

30. **Eine Naeherung, die einmal zugeschlagen hat, schlaegt wieder zu.**
    Fehler 52. `sqrt(eps)/2` dreimal an einem Tag, und zwar nachdem ich
    eigens eine Hilfsdatei angelegt hatte, damit es nicht wieder
    passiert. Die Datei allein genuegt nicht -- die naheliegende Zahl
    schreibt sich von selbst hin. Was hilft: die Hilfsfunktion **statt**
    der Zahl aufrufen, auch wenn man die Zahl zu kennen glaubt, und wo
    die exakte Zahl nicht der Gegenstand des Tests ist, sie gar nicht
    behaupten.

28. **Ein naheliegendes Mass ist nicht das gesuchte Mass.** Fehler 50.
    Gefragt war, was eine Baurichtung an **Nachgiebigkeit** kostet;
    gemessen habe ich, was sie an **Material** kostet, weil das leichter
    zu messen war. Beides klingt nach demselben und ist es nicht: Vier
    Prozent an einer Anbindung wiegen mehr als zwanzig im Vollmaterial.
    Wenn ein Ersatzmass einspringt, gehört dazugesagt, dass es eins ist
    -- und am Ende die Größe gemessen, um die es ging.

27. **Eine hergeleitete Größe gehört an eine Stelle, und sie gehört
    geprueft.** Fehler 49. Dieselbe Schranke stand zweimal im Code: im
    Mustertest richtig hergeleitet, im Kettentest falsch behauptet. Dass die
    falsche Fassung ueberdauert hat, lag nicht am Nichtwissen -- ich hatte sie
    Wochen vorher selbst korrigiert -- sondern daran, dass sie an zwei Stellen
    stand. Und sie war selbst nirgends geprueft: Sie war Schranke in zwei
    Testreihen, aber kein Test fragte, ob der Filter die Folge, die sie
    nachrechnet, überhaupt erzeugt. Wer eine Schranke hinschreibt, schreibt
    den Test dazu, der sie gegen die Sache prueft statt gegen sich selbst --
    und einen, der behauptet, was **nicht** gilt.

25. **Eine Fehlerklasse nicht an einer Stelle beheben.** Fehler 48. Der
    kritische Ausdruck stand dreimal im Rueckwaertsgang; ich habe die
    gemeldete Stelle behoben und die Meldung für erledigt erklärt, statt zu
    fragen, wo derselbe Ausdruck noch steht. Danach reicht es auch nicht, den
    Test zu schreiben, der den behobenen Fall deckt -- erst dieselbe Suche
    noch einmal, **breiter**, zeigt, ob die Klasse erledigt ist. Und wenn
    dieselbe Rechnung an mehreren Stellen steht, gehört sie an **eine**;
    dann kann sie nur einmal falsch sein.

26. **Eine Schranke gilt für den Wertebereich, den sie annimmt.** Zweite
    Hälfte von Fehler 48. "Auf den größten Term normiert ist alles in
    [0, 1]" stimmt nur für nicht negative Terme. Dass die gedruckte Dichte
    1 ueberschiesst, steht seit Wochen in diesem Dokument -- und `1 - rho`
    wird dadurch negativ. Beim Herleiten einer Schranke die Vorzeichen
    mitnehmen, nicht nur die Groessenordnungen.

24. **RuntimeWarnings sind Befunde, keine Begleitmusik.** Fehler 46. Eine
    Warnung aus **eigenem** Quelltext ist ein Fehler, bis das Gegenteil
    gezeigt ist. Und sie wiegt mehr als eine gruene Suite: Tests prüfen die
    Faelle, die man sich vorgestellt hat, Warnungen melden die, die wirklich
    vorkamen. Beim Nachstellen `np.seterr(invalid="raise", divide="raise",
    over="raise", under="ignore")` setzen, nicht `all="raise"` -- der
    harmlose Unterlauf kommt sonst zuerst und verdeckt die Stelle, die man
    sucht. Genau das ist hier beim ersten Versuch passiert.

21. **Wenn eine Prüfung nicht laufen kann, das in den Commit schreiben.**
    Fehler 43. "ruff sauber" stand im Dokument, waehrend ruff blockiert war.
    Ein nicht ausgefuehrter Test ist kein bestandener, und ein Vermerk, der
    das verwischt, ist schlimmer als keiner.

19. **Entscheidungen auch in der Umgebung nachziehen.** Fehler 40: Die
    Entscheidung gegen pymeshfix stand im Dokument, aber das Paket blieb
    installiert und als nötig eingetragen. Eine Entscheidung, die nur im
    Text steht, ist keine.

---

## Verbesserungen, die ich vorgemerkt habe

Nichts davon ist gerade dran; es soll nur nicht verloren gehen.

| Was | Wann | Warum |
|---|---|---|
| Momentenverteilung als Ausgleichsproblem mit sechs Nebenbedingungen statt der geschlossenen Formel | wenn eine raeumlich schiefe Auswahl gebraucht wird | traefe jede Knotenmenge exakt, näher an RBE3 |
| Punkt-in-Körper schneller machen (Strahl je Gitterlinie statt je Punkt, wie pyMOTOs `voxelize`) | wenn die Voxelisierung stoert | derzeit rund 6.000 Punkte je Sekunde; bei 150.000 Voxeln und feinem Netz Minuten |
| Regressionstest über ein abgelegtes Referenzfeld statt über einen Hash | wenn der erste Regressionstest kommt | OP-4, bitgenaue Hashes sind nicht stabil |
| Beulanalyse als Eigenwertproblem in scikit-fem | M6, falls gebraucht | `*BUCKLE` entfällt mit CalculiX als Normalweg |
| RAM-Begrenzer: echte Speicherspitze (mit Aufbau) vor dem Lauf abschätzen, mit deutscher Meldung abbrechen statt auslagern | wenn die Optimierung und Funktion fertig sind (Nutzer, 03.11.2026) | `optimize/planer.py` zählt nur die Löserfelder; Aufbauspitze bei 1 mm 14,2 GB (Abschnitt „Feinste Voxelgröße“) |
| Mehrkern-Ausführung (Threads im Matrix-Vektor-Produkt des Mehrgitters, bitgleich) | nach der Entscheidung des Nutzers; Messung liegt vor | 8 bis 14 % je Iteration gemessen (Abschnitt „Löser-Feinabstimmung“), keine neue Abhängigkeit |
| Bereinigung: alter Code, überholte Spikes, veraltete Listen und Dokumente | wenn Optimierung und Funktion fertig sind (Nutzer, 03.11.2026) | erst Bestandsaufnahme ohne Löschen, Nutzer bestätigt die Liste |
| Auslieferung: signiertes Paket | nach M8 | OP-7; das Programm soll auf anderen Rechnern laufen |
| Im Bericht "reproduzierbar bis auf Loesertoleranz" schreiben statt "deterministisch" | M8 | OP-10; mit AMG stimmen zwei Läufe auf rund zehn Stellen überein, aber nicht bitgenau |
| Die doppelte Krümel-Logik in `design/mindestgroesse.py` und `manufacturing/mindestdurchmesser.py` zusammenlegen | wenn eine dritte dazukommt | Beide haben `kruemel`, `tragend` und `unter`. Noch bewusst getrennt: Die Voxelfassung rechnet mit einer Messunsicherheit, die Netzfassung ist exakt -- ein gemeinsamer Vorfahr würde das verwischen |
| Mindestgröße schon am Voxelergebnis melden, nicht erst am Netz | M7 | Die Messung steht; es fehlt nur, sie in den Bericht und in eine Warnung zu haengen |
| ~~`xold1`, `xold2` **und der Bezugswert c0** in den Checkpoint~~ | **erledigt 13.10.2026** | Bitgenau, geprueft mit `np.array_equal` durch den ganzen Befehl. **Das entscheidende Feld war `offset`** und stand auf keiner Liste: der Asymptoten-Faktor je Variable (`shift = offset * dx`). Mit `xold1`, `xold2` und c0 allein blieb die Abweichung bei 1,78e-02; `low` und `upp` mitzusichern ändert nichts, weil sie daraus neu gebildet werden. Dazu eine **Kennung** im Checkpoint, weil dasselbe Bauteil in zwei Lagen dieselbe Elementzahl hat und eine Laengenpruefung das nicht merkt. Siehe `befunde.md`, "Bitgenaues Fortsetzen" |
| Krümelgrenze an der **Dicke** messen, nicht an der Fläche | vor der nächsten Mindestgroessenmessung | Angestossen von einer Frage des Nutzers (13.10.2026): Er schlug vor, je Schicht mindestens `n^2` Voxel je Gruppe zu verlangen. Nachgerechnet begrenzt ein Flaechenmass die Breite **nicht** -- ein Band von 1 x 16 Voxeln hat 16 Voxel und 0,75 mm Durchmesser. Unsere Krümelgrenze `4*h^2` ist genau so ein Flaechenmass und lässt damit ein ein Voxel breites Band als tragend durchgehen. Das richtige Mass haben wir schon: den Innenkreis aus der Distanztransformation. Betrifft die **Messung**, nicht die Optimierung |
| Mindestgröße als Nebenbedingung statt als Nachpruefung | eigener Schritt, nach v1 | Die differenzierbare Fassung derselben Idee steht bei Fernandez u.a. 2020 (erodierte und dilatierte projizierte Felder, Integralmasse) -- die Quelle fuehren wir schon. Damit würde aus "wir hoffen, der Filterradius genuegt" ein "wir erzwingen es". Voxelzaehlen taugt nicht: nicht differenzierbar, und es arbeitet am binarisierten Feld, das waehrend des Laufs nicht existiert |
| Spiegelsymmetrie als Nebenbedingung | wenn ein Nutzer sie braucht | nTop hat sie (Planar Symmetry), wir nicht. Bei symmetrischen Bauteilen fast immer gewuenscht und billig zu bauen: die Dichte beider Seiten koppeln. Ohne sie liefert die Optimierung bei symmetrischer Aufgabe unsymmetrische Entwuerfe, weil lokale Optima nicht symmetrisch sind |
| Hoechstdicke als Nebenbedingung | nach v1 | nTop hat sie (Max Feature Size), wir nur die Mindestdicke. Bei FDM hat sie einen handfesten Grund, den nTop nicht nennt: Dicke Stellen kuehlen langsamer und verziehen sich. Die Formulierung steht bei Fernandez u.a. 2020, die schon in den Quellen stehen |
| Bewegungsgrenze an beta koppeln statt fest 0,2 | zusammen mit der ohnehin vorgemerkten Prüfung der Bewegungsgrenze | Kumar und Fernandez (arXiv 2204.07333) nutzen eine beta-abhaengige Bewegungsgrenze, die mit steigender Schärfe kleiner wird -- ausdrücklich gegen die wachsende Nichtlinearitaet der Projektion. Belegte Vorlage für eine Frage, die bei uns offen war |
| Mehrere Baurichtungen in **einer** Nebenbedingung statt m Kurzsimulationen | M7, bevor die Kurzsimulation gebaut wird | Dieselbe Arbeit bewertet m Kandidatenrichtungen je Iteration und fasst sie mit einer r-Norm zusammen, so dass die Optimierung der am wenigsten einschraenkenden Richtung folgt. Der teure Teil wird nur einmal gerechnet. Billiger und besser als m vollstaendige Läufe |
| Fuellrichtung als Entwurfsgroesse | **eigener Meilenstein, wenn überhaupt** | Zhang u.a. (Additive Manufacturing 2023) optimieren Geometrie und Rasterwinkel gleichzeitig und richten die Füllung an den Spannungspfaden aus. Unsere Materialrichtung ist durch die Aufbaurichtung festgelegt; wir lassen damit Tragfaehigkeit liegen. Setzt voraus, dass der Nutzer die Füllung im Slicer steuern kann -- also eine Entscheidung über den Anwendungsfall, nicht nur über Rechenverfahren |
| ~~MBB-Vergleich mit n_S = 3 rechnen~~; **Q je Element bleibt offen** | gerechnet 12.10.2026, Rest ist eine Entscheidung des Nutzers | Mit der Eichung auf drei stimmen E und W auf 1,2 und 0,1 Punkte (vorher 61 und 89 daneben). Offen bleibt, ob Q **je Element** aus der wirklich im Gebiet liegenden Stuetzenzahl geeicht werden soll: exakt ueberall, aber eine echte Abweichung von Quelle und pyMOTO, und der bitgenaue Vergleichstest braeche. Betrifft nur Gebiete, die seitlich dünn sind -- ab drei Elementen Dicke ist der Fehler 0,3 Prozent |
| ~~Warnen, wenn eine geschützte Zone in der gewaehlten Lage schwebt~~ | **erledigt 13.10.2026** | `unerreichbare_elemente` rechnet auf dem vollen Entwurfsraum und `baue_aufgabe` warnt mit Namen der Zone. Am Testteil in der Lage 'hochkant' sind die einzigen nie stuetzbaren Elemente des ganzen Bauteils genau die zwoelf in einer geschützten Zone. **Die Notiz nannte den falschen Ort:** nicht das obere Schraubenloch (gemessen 0 von 240), sondern die Wandung des grossen Lochs -- 5 mm Loch sind 2,5 Voxel und werden von der 45-Grad-Treppe ueberbrueckt, 15 mm sind 7,5 Voxel und nicht. Der Befund vom 11.10. betraf ausserdem einen **anderen** Fall: dort hatte der Optimierer leergeraeumt, nicht die Geometrie |
| ~~Bemassung einer Messaufgabe maschinell prüfen~~ | **erledigt 14.10.2026**, `spikes/_bemassung.py` | `h <= d_min/3` und `R_xy = 1,707 * d_min <= 0,17 * Hoehe` sind ausrechenbar. Dreimal (Fehler 54, 59, 61) habe ich sie nicht nachgerechnet und etwas anderes gemessen als die gestellte Frage. Eine Funktion, die beide Verhältnisse zurueckgibt und bei Überschreitung meldet, kostet zwanzig Zeilen und ersetzt die Disziplin. **Beim Hinschreiben kam heraus:** Beide Regeln zusammen ergeben `Hoehe >= 30,1 * h` -- h kuerzt sich heraus, eine zu kleine Aufgabe ist durch feinere Voxel nicht zu retten, sie braucht mindestens rund 31 Elemente über die Bauteilhoehe. **Nebenbefund:** Die Standardaufgabe in `tests/test_kette_mit_filter.py` (12 x 8 x 5, h = 1,0, d_min = 1,5) verletzt beide Regeln deutlich (h ist das Dreifache des Erlaubten, R_xy/Hoehe = 32 %). Für Gradiententests ist das gleichgueltig -- sie prüfen Ableitungen, keine Konvergenz -- für jede Aussage über das Laufverhalten nicht |
| MMAs Teilloeser als Anzeichen für ein unerfuellbares Ziel | M6, Schritt 5 | Auf beiden unerfuellbaren Aufgaben (G = 1,423 und 3,459) meldete pyMOTOs Teilloeser `MMA Subsolver: itt = 400, at epsi = 1.000e-08` -- er lief in seine Iterationsgrenze. Auf den erfuellbaren Faellen kam die Meldung nicht. Wenn das trägt, wäre es ein Anzeichen **waehrend** des Laufs statt erst am Ergebnis, und die Nachrechnung könnte frueher greifen. **Ungemessen** -- zwei Faelle sind kein Befund, und die Meldung kommt aus einer fremden Bibliothek, deren Verhalten sich mit einer neuen Fassung ändern kann |
| Warmstart der Nachrechnung aus einem zerstoerten Entwurf | wenn die Nachrechnung am echten Teil läuft | Jeder Durchlauf setzt auf dem vorigen auf. War die Bedingung im vorigen unerfuellbar, ist dessen Entwurf zerstoert (Nachweis 14,655 gegen 1,224 ohne Bedingung) -- der Warmstart erbt ihn. Ob ein Start vom **unbeschraenkten** Entwurf schneller zum haltenden Volumen führt, ist **ungemessen**; es wäre ein Lauf mehr je Durchlauf. Siehe `befunde.md`, 'Nachtrag: dieselbe Messung auf einer bemassten Aufgabe' |
| Iterationsbudget eines Warmstarts beziffern | vor dem nächsten Schritt | `baue_laeufer` gibt jedem Durchlauf voreingestellt das **volle** Budget eines frischen Laufs obendrauf. Bewusst grosszuegig, weil der Fehler in dieser Richtung nur Rechenzeit kostet. Ein Warmstart beginnt aber bei beta = 16 und einem fertigen Entwurf und duerfte deutlich weniger brauchen -- **nicht gemessen**. Am kleinen Pruefkoerper genuegten 80 Iterationen für den Fall bei 99 N, was nichts beweist |
| Die Einschachtelung am echten Teil nachsehen | wenn die Nachrechnung am echten Teil läuft | Dass die Formel ueberschiesst, ist am Stellvertreter belegt (r = 14,655 aus der bemassten Messung, eingesetzt in die Regel). **Ein vollstaendiger Lauf, in dem die Einschachtelung wirklich greift, fehlt** -- er kostet auf der bemassten Aufgabe vier Durchläufe zu je rund 300 s |
| Le et al. (2010) im Volltext lesen | wenn die Nachrechnung am echten Teil läuft | Die adaptive Normierung `c_k` ist nach der Beschreibung im Konzept gebaut; das Konzept selbst vermerkt zur Quelle 'nicht im Volltext geoeffnet'. Zwei Suchen bestaetigen den **Mechanismus** (Neuskalierung anhand des echten und des genaeherten Spannungsmaximums, P-Norm als Aggregat), nicht aber die genaue Mischungsform -- ob die Dämpfung auf `c` oder auf das Verhältnis `max/pnorm` wirkt. Gebaut ist `c <- alpha * (max/pnorm) + (1 - alpha) * c`. Der Unterschied ändert die Einschwinggeschwindigkeit, nicht den Fixpunkt; belegt ist er trotzdem nicht |
| ~~Zylinder, Hohlzylinder und Quader anklickbar machen~~ | **erledigt 19.10.2026** | Die Flaeche unter dem Klick wird ausgewertet, nicht nur der Punkt (`ui/flaechen.py`): Eine Zylinderflaeche gibt Achse, Mitte, Radius und Laenge her -- am Testteil auf 0,000 mm genau --, eine ebene Flaeche ihre Ausdehnung. Ein Lager an einer Bohrung wird dadurch zum Zylinder, ein geschuetzter Bereich zum Hohlzylinder oder zum gedrehten Quader. Nur ein freistehender Quader ohne angeklickte Flaeche bleibt der Datei. **Diese Zeile stand noch offen da und hat am 24.10.2026 eine Durchsicht von aussen zu einer falschen Empfehlung gefuehrt** -- der dritte Fall derselben Art |
| Die Auslastung 'vorher' ausweisen | wenn der Aufwand vertretbar scheint | Masse und Nachgiebigkeit stehen seit dem 19.10.2026 mit beiden Spalten im Bericht. Die **Auslastung** des vollen Entwurfsraums fehlt: `nachrechnung.auslastung_vollstaendig_gefuellt` gäbe sie, kostet aber drei Faktorisierungen je Lastfall -- so viel wie die Prüfung am Ergebnis selbst, am Beispielteil rund eine Minute. Ob der Nutzer das für eine Vergleichszahl zahlen will, ist seine Entscheidung und keine, die ich still treffen sollte |
| ~~Einen Lauf nicht am gescheiterten Nachweis verlieren~~ | **erledigt 19.10.2026** | Gemessen beim ersten Lauf aus dem Fenster: Nach sechs Iterationen war der Entwurf zu 71 Prozent grau, binarisiert zerfiel er in freischwebende Inseln, und der AMG meldete richtig ein unbrauchbares Residuum. **Der ganze Lauf war damit verloren** -- STL und Dichtefeld lagen da, aber der Bericht wurde nie geschrieben. Bei einem langen Lauf wäre das bitter. Die Prüfung sollte ihr Scheitern als Warnung in den Bericht geben, statt den Ablauf abzubrechen; das betrifft auch die Kommandozeile und braucht eigene Tests |
| ~~Markierung durch Anklicken~~ | **vollstaendig erledigt 19.10.2026** | Das Konzept verlangt: "3D-Fenster, in dem Kraefte, Lager, geschuetzte Bereiche und Bettflaechen durch Anklicken markiert werden". Alle vier gehen; siehe die Zeile oben |
| ~~Kennzahlen vorher und nachher~~ | **erledigt 19.10.2026** | Masse, Steifigkeit und Auslastung stehen vorher und nachher im Bericht, das Ergebnisnetz steht in der 3D-Ansicht. Die Zeile nannte beides noch als offen; das 3D-Ergebnis kam mit a339d2b, die Auslastung mit 4859c1c |
| Den Beschleunigungsfaktor an einem zweiten Bauteil nachmessen | wenn ein Teil mit vielen Rundungen vorliegt | `embreex` bringt am Kragarm Faktor 38 (336,24 s auf 8,78 s) bei bis aufs Element gleichem Ergebnis. Der Aufwand der Kandidatensuche hängt aber an der **Dreieckszahl**, und die ist bei einem Teil mit vielen kleinen Rundungen um Groessenordnungen höher. Ob der Faktor dort haelt, ist **ungemessen** |
| VTK und pyvista aus PyPI holen, um PySide6 anheben zu können | wenn eine neuere Qt-Fassung gebraucht wird | PySide6 ist auf 6.8.3 festgenagelt, weil 6.12 eine ICU ohne Namensumbenennung verlangt und conda's ICU 78 nur die umbenannten Namen führt (alle 20 verlangten fehlen, gemessen). Die ICU kommt über `pyvista -> vtk-base -> qt6-main` herein. Holt man vtk und pyvista aus PyPI, fällt qt6-main weg und die Begrenzung mit ihm. **Ungemessen**, und es wäre eine Änderung an einer Stelle, die läuft -- VTK aus PyPI ist ein anderer Bau. Siehe `umgebung.md` |
| Den Anlaufeffekt an mehreren Teilen messen | bevor aus den 34 Prozent eine Korrektur wird | Gemessen ist **ein** Kragarm (9.920 Elemente, 60 Prozent Reduktion): Der Anlauf kostete 1,225 s je Iteration, der ganze Lauf im Median 1,638 s. Ob das mit der Elementzahl, dem Volumenanteil oder der Form zusammenhaengt, ist offen. Solange steht die Zahl in einer Warnung und nicht in einer Formel -- aus einer Messung einen Faktor zu machen wäre Fehler 40 mit umgekehrtem Vorzeichen |
| Das Potenzgesetz über Voxelgrößen nachmessen | mit dem Voxelschieber in M8 | `schaetze` passt bei mehreren Messpunkten `t = a * n^b` an. Der Weg ist getestet (ein bekanntes Gesetz wird auf neun Stellen zurueckgewonnen), aber **an keiner echten Aufgabe nachgemessen**. Gebraucht wird er erst, wenn die Oberfläche die Zeit vor dem Start anzeigen soll; dort gehört eine Reihe über drei Voxelkanten dazu |
| Gezaehlten Speicher gegen den Prozessspeicher halten | wenn die Frage 'passt das in den Arbeitsspeicher' gestellt wird | `speicher_bytes` zählt die Felder des Lösers -- wiederholbar und nachrechenbar, aber nicht der ganze Prozess. Am Beispielteil sind allein die Matrixeinträge 134,7 MB. Wie weit die gezählte Zahl vom wirklich belegten Speicher abweicht, ist **nicht bestimmt**; für eine Warnung vor dem Auslagern wäre genau das nötig |
| ~~Festigkeit auf dem Tetraedernetz nachrechnen~~ | **erledigt 18.10.2026** | Das Konzept verlangt sie in Ebene 3 ausdrücklich: 'Dieselbe Festigkeitsformel wie in der Optimierung, aus dem Spannungstensor je Element', und 'Bei Grenzwertueberschreitung im Nachweis meldet das Programm Auslastung und Abweichung zum Voxel-FE'. Gebaut ist bisher nur der Vergleich von **Nachgiebigkeit und Volumen** (M3, `validation/nachweis.py`). M6 hat die Festigkeit im Voxelmodell gebaut, M7 ist laut Konzept nur die Druckausrichtung -- **kein Meilenstein beansprucht diese Arbeit**. Solange prueft das Programm die Festigkeit mit demselben Verfahren, mit dem es optimiert hat; Treppenraender und Glättung bestätigt es damit nicht |
| Lasteinleitungszone für die Kurzrechnung in Millimetern statt in Lagen | **ungemessen**, wenn die Kurzrechnung am echten Teil läuft | Die Zone ist in Elementlagen definiert (getroffene plus zwei). Vergroebert die Kurzrechnung auf die doppelte Voxelkante, verdoppelt sich ihre **physikalische** Reichweite, waehrend das Bauteil gleich gross bleibt. Gemessen an einem 24 x 12 x 6 mm Quader bleibt schon bei 1,5-facher Kante **kein** Element mehr zu bewerten. Physikalisch spricht einiges für Millimeter -- die Zone gibt es wegen Saint-Venant, also wegen eines Abstands. Nicht geändert, weil dieselbe Funktion den Festigkeitsnachweis aus M6 trägt; das wäre eine Änderung am Nachweis |
| Geometrie je Kandidat neu laden | wenn die Kurzrechnung an einem STEP-Teil läuft | `kurzrechnung` ruft `baue_aufgabe` je Ausrichtung, und das laedt die Datei jedes Mal neu -- bei STEP samt Vernetzung. Die teure Voxelisierung ist über die Referenzvoxelisierung schon geteilt, das Laden nicht. Ein Parameter `geometrie=` an `baue_aufgabe` wäre die Entsprechung zu `referenz=`. **Ungemessen**, ob es ins Gewicht fällt; am STL-Testteil nicht |
| ~~Das 10-Prozent-Band ersetzen oder streichen~~ | **erledigt 18.10.2026: gestrichen** | Die Abnahme hat gezeigt, dass es seinen Zweck nicht erfuellt: Bei `balken_quer` meldete die Kurzrechnung 244 Prozent Abstand, nach der Optimierung waren es 0,39 -- ein praktischer Gleichstand, den das Band als eindeutig einstufte. Der Abstand der Kurzrechnung uebersetzt nicht in den Abstand danach (Verhältnisse 2,40/9,45/3,44 gegen 1,81/1,76/1,004). Drei Moeglichkeiten: das Band deutlich weiten (ungeeicht, drei Punkte reichen nicht), es streichen und **immer** alle drei Kriterien ausweisen statt eines zu wählen, oder die Stufenfolge durch eine Darstellung ersetzen, die dem Nutzer die Abwaegung lässt. Siehe `befunde.md`, 'Die Abnahme von M7' |
| ~~Den Nachweis aus dem Programm heraus erreichbar machen~~ | **erledigt 24.10.2026** | Der Festigkeits- und Steifigkeitsnachweis am fertigen Netz laeuft jetzt als Schritt des Laufs (`validation/am_netz.py`), mit den echten Auswahlobjekten statt mit der Ebenen-Vergleichsvorrichtung. Der Steifigkeitsvergleich aus M3 und der CalculiX-Weg bleiben eigene Werkzeuge -- sie vergleichen Verfahren, nicht Bauteile |
| Den Festigkeitsnachweis an einem gekerbten Teil messen | **ungemessen** | Die 12,5 Prozent Abweichung stammen von einem Zugstab ohne Kerbe. Ein Teil mit Bohrung hat staerkere lokale Spitzen, und gerade dort duerfte der Unterschied zwischen Treppenrand und glattem Netz größer sein. Die Zahl ist **keine** obere Schranke |
| Die Spannungsauswertung über CalculiX fuehren | wenn Ebene 3 als unabhaengig gelten soll | Gerechnet wird heute mit dem eigenen Tetraeder-FE über scikit-fem. Das Konzept nennt für Ebene 3 CalculiX; der Adapter ist da (`validation/calculix.py`), die Spannungsauswertung darüber nicht. Solange teilen beide Seiten des Vergleichs zwar nicht das Element, aber denselben Loeserbaukasten |
| Duesenbreite ins Druckerprofil | wenn die Netzprüfung ernst wird | Die Untergrenze, unter der die Netzprüfung nicht meldet, steht als Vielfaches der Schichthöhe da (zwei), weil die Duesenbreite nicht im Profil steht. Gemeint ist aber die Duesenbreite: Was schmaler frei liegt als eine Bahn, zieht der Perimeter selbst mit. Lieber eine hergeleitete Größe als ein stiller Vorgabewert -- aber die richtige Größe wäre besser |
| ~~Voxelisierung dauert je Bauteillage sehr unterschiedlich lang~~ | **erledigt 11.10.2026** | Gemessen: trimesh schiesst entlang z, die Kosten wachsen mit dem Weg durchs Bauteil (12,5 s bei 25 mm, 113,6 s bei 150 mm, gleiche Elementzahl). Gerechnet wird jetzt in der kuerzesten Lage, jede andere achsparallele entsteht durch Umsortieren -- bitweise geprueft gegen die direkte Rechnung. Am Testteil 2237 auf 616 s, mit wiederverwendeter Referenz auf 316 s. Siehe `geometry_in/achsvertauschung.py` |
| Optimierer findet in Lage W einen 14 % schlechteren Entwurf als einen zulässigen, den wir hinschreiben können | **eigener Befund, unabhaengig von der Quelle** -- vor der M5-Abnahme | Gegenprobe bei 120 x 40: mit Filter optimiert c = 280,79, der unbeschraenkte Entwurf nachgefiltert c = 245,97. In N und S ist der Optimierer 25- bis 48-mal besser als der naive Weg, in W schlechter als er. Verdacht: Startpunkt oder Bewegungsgrenze bei vielen Schichten; ungemessen. Siehe `befunde.md`, "MBB in vier Baurichtungen" |
| ~~Fortsetzung auf xi_0 im Ueberhangfilter~~ | **erledigt 10.10.2026: gemessen, wird nicht gebaut** | Der Effekt tritt auf, kostet aber keine Druckbarkeit -- kein Element wechselt beim Nachfiltern die Schwelle. Siehe `befunde.md`, "Stoert der Dichteanstieg?". Dieselbe Messung hat `sqrt(eps)/2` als falsche Schranke im Kettentest aufgedeckt |
| ~~beta_ende = 16 und den beta-Fahrplan mit Filter in der Kette nachpruefen~~ | **erledigt 13.10.2026** | Gemessen an den etablierten Faellen aus `beta_ende.py`: Von 150 auf 250 Iterationen wechseln **0,00 und 0,36 Prozent** der Elemente die Binarisierung -- im Rauschboden. c gewinnt 0,015 bzw. 0,076 Prozent, der kleinste Durchmesser bleibt bei 3,750 mm, keine Krümel, keine Warnung. Die Zahlen vom 06.10. übertragen sich auf die Kette mit Filter; 150 Iterationen genuegen. Siehe `befunde.md`, "150 Iterationen genuegen" |
| Mindestdurchmesser mit Ueberhangfilter neu messen | M5, sobald der Filter in der Kette hängt | Langelaar (2017), Abschnitt 3.4.4: 'Neither the AM filter nor the Heaviside projection preserve length scale.' Die Einhaltung aus M2 wurde ohne den Filter gemessen und gilt damit nicht unbesehen weiter |
| Bewegungsgrenze mit Ueberhangfilter prüfen | M5 | In der Arbeit brauchte OC mit dem Filter 0,01 statt 0,05. Unsere Voreinstellung ist 0,2; wir rechnen zwar mit MMA, aber ob das trägt, ist ungemessen |
| beta_ende von 8 auf 16 anheben, sonst nichts | **Entscheidung des Nutzers**, Zahlen vollständig | Gemessen am isotropen M4-Fall: Mnd fällt von 9,8 auf 2,8 bzw. 0,4 Prozent und die Nachgiebigkeit **zugleich** von 93,41 auf 88,71 bzw. 87,56 -- schaerfer ist also nicht teurer, sondern besser. Mit beta_ende = 8 liegen wir im Grauanteil dort, wo Langelaar ganz ohne Heaviside landet. Beide Vorbehalte sind ausgeraeumt (siehe `befunde.md`, "beta_ende: die beiden fehlenden Messungen"): sechs Läufe ohne Warnung, Restschwankung 0,003 bis 0,049 Prozent, und der kleinste tragende Durchmesser bleibt in allen Faellen bei 4,750 mm -- weil die Projektion mit eta = 0,5 die Binarisierungsschwelle gar nicht verschieben kann. Wer beta anhebt, muss die Iterationszahl mitanheben: 32 braucht 125 Iterationen allein für die Fortsetzung |
| eta im Lauf nachziehen (volumenerhaltendes Heaviside) | **nur mit Mindestgroessenmessung**, wenn überhaupt | Langelaar zieht eta bei jedem beta-Schritt so nach, dass die Volumenbedingung erfuellt bleibt. Unsere Projektion hat eta schon als Parameter, nur die Schleife nutzt es nicht. Das ist dieselbe Stelle, an der Fehler 22 entstand -- nur dort einmalig am Start behandelt statt bei jedem Schritt. **Nachgerechnet hat das aber einen Preis:** eta ist genau der Parameter, der die Binarisierungsschwelle verschiebt (eta = 0,6 erodiert, 0,4 dilatiert). Genau daher kommt Langelaars Laengenskalenverlust, den wir mit festem eta nicht haben |
| ~~Im Nachweis dieselbe Geometrie auf beiden Seiten~~ | **erledigt, Eintrag war ueberholt** | `nachgiebigkeit_voxelmodell` binarisiert selbst bei 0,5 und bildet Lastfläche, Volumen **und** Steifigkeit aus derselben Maske; der Docstring sagt es ausdrücklich. Der Eintrag stand trotzdem noch als offen da und ist beim Durchsehen am 13.10.2026 aufgefallen -- eine erledigte Zeile, die offen aussieht, kostet beim nächsten Mal dieselbe Prüfung noch einmal |
| ~~Abbruchkriterium auf die Nachgiebigkeit umstellen statt auf max abs(drho)~~ | **erledigt 13.10.2026, aber anders als vorgeschlagen** | Nicht auf die Nachgiebigkeit -- die verwechselt die Ebene **vor** dem letzten beta-Sprung mit Konvergenz und feuert genau bei `fortsetzung_fertig_ab`, mit 11 bis 19 Prozent Abweichung im Entwurf. Stattdessen dieselbe **Größe** wie im Konzept (Änderung von x) mit einem robusten **Mass**: die Wurzel aus dem Mittel der Quadrate, Schwelle 5e-3. Damit bleibt es innerhalb des Konzepts, das die Abstimmung in M2 ohnehin vorsieht. Gemessen: feuert bei 137 und 128, Bauteil weicht um 0,00 und 0,21 Prozent ab -- weniger als die 0,36 Prozent zwischen einem 150er- und einem 250er-Lauf. Siehe `befunde.md`, "Das Abbruchkriterium" |
| Warnung, wenn der Filterradius gross gegen den Entwurfsraum ist | wenn die GUI kommt | Ueber etwa 17 % der Bauteilhoehe konvergiert die Schleife nicht mehr; die Warnung käme besser vor dem Lauf als danach |
| Abbruchbedingung über mehrere Iterationen halten, nicht nur in einer | wenn die gesparten Iterationen verlaesslich sein sollen | `rms|dx|` liegt am Laufende bei 0,004 bis 0,005, die Schwelle 5e-3 also im Bereich der eigenen Schwankung. Der Feuerpunkt ist damit empfindlich; eine etwas strengere Schwelle feuert später oder nie. Harmlos, weil die Fehlerrichtung guenstig ist (nicht feuern = Verhalten von vorher), aber die gesparten 12 bis 21 Iterationen sind keine Zusage |
| Das Verhältnis Filterradius zu Entwurfsraum als **Auskunft** in den Bericht | zusammen mit der nächsten Berichtsarbeit | Nicht als Warnung mit Schwelle -- der Befund vom 05.10. sagt ausdrücklich, dass es die Regel "bis x Prozent geht es" nicht gibt (bei Volumenanteil 0,15 scheitern schon 10 Prozent, bei 0,35 trägt 17). Als Zahl ohne Urteil hätte sie mir Fehler 59 erspart: Ich hätte 42,7 Prozent gesehen, bevor ich aus der Messung geschlossen habe |
| ~~Unterbefehl `fortsetze` für die Kommandozeile~~ | **erledigt**, der Befehl gibt es samt bitgenauem Checkpoint (siehe oben, 13.10.2026). Die Zeile stand noch offen da und ist bei der Durchsicht am 19.10.2026 aufgefallen -- zum zweiten Mal dieselbe Art Fund wie am 13.10. |
| Geometrischer Multigrid-Löser speziell für Voxelnetze (Amir, Aage, Lazarov 2014) | eigene Planung; Profil liegt vor (01.11.2026) | Der AMG-Löser macht rund 70 % der Iteration (Aufbau der Hierarchie 21 s plus CG 17 bis 20 s von je 60 s, gemessen). Die Hierarchie wird **nicht** gehalten: Im vollen Lauf war Halten 34,56 % langsamer (29.10.2026); die frühere Angabe „Hierarchie halten ×1,125“ stammte aus vier Iterationen und gilt nicht für den ganzen Lauf. MTOP mit 2-mm-FE ist 10-mal schneller, aber zu ungenau (c +5,1 %, Auslastung −17,7 %) und abgelehnt. **Faktor 2 bis 3 ist eine Schätzung, nicht gemessen**; der Aufwand ist groß. Plan: `docs/plan_multigrid.md` (02.11.2026). **Stufe 1 gemessen 02.11.2026:** Galerkin + Tschebyschow 3 braucht 20 bis 35 % der AMG-Zeit im Löser, Abnahme erfüllt; Stufe 2 (Einbau, wählbar mit `verfahren="mehrgitter"`, Standard AMG) fertig 02.11.2026; **Stufe 3 gemessen 02.11.2026:** Laufzeit 49,6 % des AMG-Laufs, c −0,034 %, 0 Rückfälle, Auslastung des Nachweises −2,27 % (Kriterium ±0,9 % verfehlt, Entwurf oder Netz nicht getrennt; **danach geklärt:** mit Netzstreuung vereinbar, Kriterium zu eng, Abschnitt „Streuung des Nachweises und Restprofil“); **Standard auf Mehrgitter umgestellt 03.11.2026** (Freigabe des Nutzers; „automatisch“ = direkt unter 12.000 Freiheitsgraden, darüber Mehrgitter mit Rückfall auf AMG, AMG bleibt mit `verfahren="amg"` wählbar; Abschnitt „Standard auf Mehrgitter umgestellt“) |
| ~~Aufteilung der heutigen Iteration messen, dabei MMA bei 270.525 Variablen~~ | **erledigt 01.11.2026**, `spikes/iteration_profil.py` | MMA kostet 1,5 bis 1,9 s je Iteration (2,5 bis 3,1 %), kein Hebel. Gesamte Aufteilung im Abschnitt „Profil einer 1-mm-Iteration“ |

---

## Laufende Kennzahlen

Stand 15.10.2026, nach M6 und der Durchsicht:

- 1277 Tests, alle gruen; Laufzeit 444 s. Die 62 Tests zur Druckausrichtung
  kosten davon 5,7 s, die 16 zum Messaufbau 0,07 s (gestellte Uhr).
  **Gemessen, wo die Zeit hingeht**
  (`--durations=15`): Die fuenf langsamsten gehören zu `test_m4_abnahme.py`
  und machen zusammen 154,6 s. Der Abnahmelauf der Festigkeitsbedingung liegt
  mit 7,97 s auf Platz 11, die Tests der Volumen-Nachrechnung kommen in den
  ersten funfzehn nicht vor
- **Die Festigkeitsbedingung kostet je Iteration 3,5 Prozent bei 2250 und
  35,4 Prozent bei 5808 Elementen** -- eine adjungierte Lösung je Lastfall,
  mit derselben Faktorisierung wie der Zustand. Gemessen mit
  `spikes/kosten_der_bedingung.py` über `_messung`, Reihenfolgen 0,5 bis
  2,7 Prozent auseinander
- Vorher: 1160 Tests / 468 s nach Schritt 5, 1101 Tests / 413 s nach
  Schritt 4. **Der Abnahmelauf der
  Festigkeitsbedingung kostet davon 10,7 s** (zwei Läufe über 150
  Iterationen, einmal gerechnet und für die vier Tests zwischengespeichert;
  ohne den Zwischenspeicher waeren es 31,8 s)
- Vorher, Stand 13.10.2026 nach M5: 1011 Tests, rund 424 s ohne Fremdlast
  (mit einem laufenden Spiel waren es 683 s -- siehe Fehler 60). **Kein uebersprungener Test** --
  die CalculiX-Tests liefen vom 03. bis 05.10. als `skip` durch, weil Smart
  App Control das Programm blockierte (siehe `umgebung.md`)
- ruff sauber (`check` und `format`), beides nach dem Abschalten von SAC
  wirklich ausgefuehrt und nicht nur behauptet (Fehler 43)
- 25 Umgebungspruefungen bestanden
- Dichtefilter bei 153.600 Elementen: 28 MB, 8,8 ms je Richtung

---

## Wo die Rechenzeit wirklich hingeht (25.10.2026)

Anlass: Der Nutzer meldet 175,53 s je Iteration und rund sieben Stunden für
sein Bauteil (`examples/Test 1.step`, 1 mm Voxelkante, 318.087 Elemente) --
"so ein Teil dauert in Solid Edge oder Siemens NX maximal 5 Minuten". Vorher
war nie aufgeschlüsselt worden, wohin die Zeit einer Iteration geht; die
bisherigen Messungen galten einzelnen Bausteinen.

### Warum die Voxelgröße bei 1 mm feststeckt

Kein Fehler der Oberfläche. Die Schieberobergrenze ist
`min_durchmesser_xy_mm / 3` (Drittelregel, Konzept "Prüfungen vor dem
Rechnen"), und im Druckerprofil des Nutzers steht `min_durchmesser_xy_mm: 3`.
Die Statik wird damit 27-mal feiner gerechnet, als die Lastpfade es
verlangen, nur damit eine **Fertigungsregel** aufgeht. Das ist der eigentliche
Befund hinter den sieben Stunden.

### Die Aufschlüsselung einer Iteration

Gemessen mit `scratchpad/wohin_die_zeit.py` am Bauteil des Nutzers:

| Teil | 3 mm (15.741 El.) | 2 mm (46.800 El.) |
|---|---|---|
| AMG-Hierarchie neu aufbauen | 1,14 s (27 %) | 4,72 s (35 %) |
| CG-Lösen, Zustand | 1,62 s (38 %) | 4,20 s (31 %) |
| Festigkeit und Adjungierte | 1,35 s (32 %) | 3,49 s (26 %) |
| Kette, Zusammenbau, Ableitung | 0,17 s | 1,01 s |
| **je Iteration** | **4,28 s** | **13,43 s** |

Rund 287 Mikrosekunden je Element -- das trifft die 175 s des Nutzers.

### Was gemessen wurde und **nicht** trägt

- **Matrixfrei statt CSR.** Auf einem Würfelgitter haben alle Elemente
  dieselbe Elementmatrix; `K u` lässt sich als dichtes Produkt
  `(nel, 24) x (24, 24)` schreiben. Erwartet war der BLAS-Gewinn über alle
  Kerne, gemessen sind **1,0 bis 1,2x**: Das Produkt ist bandbreiten-, nicht
  rechenbegrenzt, und `bincount` läuft einkernig. Es spart nur Speicher
  (90 auf 9 MiB). Die Literatur (TOP3D-XL) nutzt matrixfrei ebenfalls vor
  allem **wegen des Speichers**, nicht wegen der Geschwindigkeit
- **Andere AMG-Einstellungen.** Jacobi-Glätter halbiert den V-Zyklus
  (122 auf 65 ms), verdoppelt aber die CG-Zahl (27 auf 54) -- netto
  schlechter. Aggressive Vergröberung ist dreimal schlechter, ohne
  Nahnullraum viermal. Die Operatorkomplexität liegt schon bei 1,16; die
  heutige Einstellung ist nicht zu schlagen
- **Präfixsummen im Brückenterm.** Siehe unten -- an der Numerik gescheitert
- **GPU.** Die gesamte schnelle Literatur 2024 bis 2026 läuft über
  CuPy/CUDA. Der Rechner des Nutzers hat eine AMD Radeon RX 5700; der Weg
  ist damit zu

### Was gemessen wurde und trägt

**Die Löser-Toleranz.** Ganzer Lauf, 40 Iterationen, 3 mm
(`scratchpad/toleranz_ganzer_lauf.py`, `scratchpad/warmstart.py`):

| Fall | Zeit | Krylov je Lösung | Nachgiebigkeit |
|---|---|---|---|
| kalt, 1e-8 (heute) | 181,9 s | 33,9 | 9,510673 |
| kalt, 1e-4 | 125,2 s | 18,7 | 9,508738 |
| warm, 1e-8 | 165,8 s | 30,7 | 9,510673 |
| **warm, 1e-4** | **112,2 s** | 14,8 | 9,515395 |
| warm, 1e-3 | 99,5 s | 10,0 | 9,513351 |

Volumen und Grauanteil bleiben gleich, die Nachgiebigkeit weicht um
höchstens 0,05 Prozent ab. Zusammen **1,62x**. Das Konzept erlaubt es
ausdrücklich: Die Löser-Toleranz steht dort als interne Konstante mit `[A]`
("Startwerte, M2 stimmt sie ab").

Das deckt sich mit Amir, Aage und Lazarov (2014), die denselben Faktor 2
messen (364 auf 183 s bei einem 3D-Kragarm) und eine **adaptive** Fassung
vorschlagen: grob rechnen, solange der Entwurf sich noch stark ändert, genau
erst zum Schluss. Amir (IJNME 2021) zeigt dasselbe mit
Spannungsnebenbedingungen -- unser Fall -- mit 80 Prozent weniger
Krylov-Iterationen.

**Die AMG-Hierarchie über mehrere Iterationen halten.** Als
Vorkonditionierer für die neue Matrix (nicht `hierarchie.solve`, das löst die
**alte** -- erster Versuch, Residuum 1,5). Die CG-Zahl wächst langsam:
27 / 31 / 33 / 36 / 41 / 51 nach 0 / 1 / 3 / 5 / 10 / 20 Entwurfsschritten.
Netto rund 1,2x.

### Der Überhangfilter ist bei feinem Netz der zweite Engpass

Gemessen mit `scratchpad/kette_fein.py` und `scratchpad/brueckenpreis.py`:

| Voxel | Elemente | Abstandspaare | Kette je Iteration | ohne Brückenterm |
|---|---|---|---|---|
| 3,0 mm | 15.741 | 8 | 104 ms | 14 ms |
| 1,5 mm | 101.764 | 42 | 2.653 ms | 68 ms |
| 1,0 mm | 318.087 | 132 | 29.687 ms | 263 ms |

Der Brückenterm kostet bei 1 mm **das 113-fache** des übrigen Filters. Grund:
Die Zahl der Abstandspaare wächst mit `(L/h)^2`, und `_brueckenkandidat` baute
für **jedes** Paar `2 + (a+b-1)` verschobene Felder neu auf. In Summe
`O(h^-6)`.

**Behoben** (siehe `Brueckenvorrat` in `manufacturing/ueberhang.py`): Je
Richtung gibt es nur `2S-1` verschiedene Verschiebungen. Werden sie einmal
gerechnet und in **derselben Reihenfolge** aufsummiert, ist das Ergebnis
bitgleich. Gemessen am Bauteil des Nutzers bei 1 mm:

| | vorher | nachher |
|---|---|---|
| Kette vorwärts | 6.927 ms | 2.326 ms (2,98x) |
| Kette rückwärts | 23.120 ms | 13.308 ms (1,74x) |
| **je Iteration** | **30.047 ms** | **15.634 ms (1,92x)** |

### Fehler 61: Präfixsummen und vierzig Zehnerpotenzen

Der erste Ansatz für den Brückenterm waren Präfixsummen -- die Summe über die
Spanne `v = -(a-1) .. b-1` ist eine Teilsumme, also `O(1)` statt `O(S)` je
Paar. Die Indizierung war richtig, die Spannensumme für sich genommen auf
1e-16 genau. Trotzdem war das Gesamtergebnis bis **0,195 daneben**, in 60 von
583 Zellen.

Grund: Bei P = 40 spannen die Terme `(1-rho)^40` vierzig Zehnerpotenzen. Zwei
Teilsummen voneinander abzuziehen löscht die kleinen Beiträge vollständig aus
-- `(1 + 1e-20) - 1` ist exakt 1. Präfixsummen sind bei dieser Streuung
unbrauchbar, unabhängig davon, wie richtig die Indizes sind.

**Lektion:** Eine Umformung, die mathematisch äquivalent ist, ist es in
`float64` nicht automatisch. Bei Exponenten dieser Größe entscheidet die
Summationsreihenfolge, und jede Beschleunigung muss **gegen die alte
Rechnung** geprüft werden, nicht nur gegen die eigene Vorstellung. Hätte ich
nur die Laufzeit gemessen, wäre der Fehler als "3x schneller" durchgegangen.
Der Befund steht als Warnung im Quelltext.

### Wo das Bauteil des Nutzers damit steht

| je Iteration bei 1 mm | heute | nach dem Brückenterm | nach der Toleranz | mit grobem Rechennetz |
|---|---|---|---|---|
| Kette | 30,0 s | 15,6 s | 15,6 s | 15,6 s |
| FE | ~145 s | ~145 s | ~90 s | ~2,5 s |
| **Summe** | **175 s** | **161 s** | ~106 s | **~18 s** |

### Offen und vorgemerkt

| Punkt | wann | Begründung |
|---|---|---|
| ~~Adaptive Löser-Toleranz statt fester 1e-8, dazu Warmstart~~ | **erledigt 25.10.2026**, siehe unten | 1,62x gemessen, Entwurf unverändert, Konzept erlaubt es (`[A]`) |
| ~~Rückwärtsweg des Brückenterms~~ | **erledigt 25.10.2026**, siehe unten | Mit 13,3 s jetzt der größte Posten der Kette. Er streut je Paar über die ganze Spanne zurück und bleibt `O(S^3)` |
| **Getrennte Netze (MTOP)**: FE grob, Dichte und Fertigungsregel fein | Konzeptänderung, zuerst vorschlagen | Nguyen und Paulino (2010). Der einzige Hebel, der die Elementzahl selbst angreift (Faktor 27). Die Drittelregel koppelt heute bewusst beides. **Vorbehalt:** Für den Überhangfilter nach Langelaar ist keine Arbeit gefunden worden, die ihn mit MTOP verbindet -- er müsste auf dem feinen Netz bleiben und wäre dann der Engpass |
| Was MMA bei 270.525 Entwurfsvariablen kostet | vor der MTOP-Planung | Nie gemessen. Bisher ging die Zeit so überwiegend in den Löser, dass es nicht auffiel |
| Reicht die Iterationszahl? | mit der MTOP-Planung | Bei 3 mm war der Lauf nach 40 von 150 fast konvergiert. Die Hochrechnung des Nutzers nennt 150 |
| Wie viele Elemente rechnet Solid Edge wirklich? | beim nächsten Lauf des Nutzers | Zwei Läufe mit 0,2 und 0,5 mm entscheiden es ohne jede Innenansicht: Wäre es die Elementkante, müsste der grobe Lauf rund 15-mal schneller sein. Eine Siemens-Patentschrift beschreibt für den Generative-Design-Löser ausdrücklich ein **gröberes** Voxelnetz bei genau aufgebrachten Randbedingungen |

### Vergleichsmaßstab aus der Literatur

Amir, Aage und Lazarov (2014), MATLAB auf einem Einzelkern: 80x40x40 =
128.000 Elemente, 50 Entwurfszyklen in **unter 15 Minuten**, 18,4
MGCG-Iterationen je Zyklus. Auf 318.087 Elemente und 150 Iterationen skaliert
wären das gut zwei Stunden -- wir brauchen sieben. Wir sind also etwa Faktor
drei von einer guten Referenzimplementierung entfernt, nicht Faktor achtzig.
**Fünf Minuten bei 1 mm Elementkante schafft nach dieser Literatur niemand**;
der Weg dorthin führt über die Elementzahl, nicht über den Löser.

### Suchtoleranz und Warmstart (25.10.2026, eingebaut)

Umgesetzt wie vorgemerkt, mit der Messung an der **eingebauten** Fassung
(nicht am Spike, der `AmgLoeser.solve` global ersetzt hatte). Bauteil aus
`examples`, 3 mm Voxelkante, 15.741 Elemente, 40 Iterationen, mit
Festigkeitsbedingung:

| Fall | Zeit | Krylov gesamt | je Lösung | Nachgiebigkeit | Volumen | grau |
|---|---|---|---|---|---|---|
| scharf (wie bisher) | 163,9 s | 2426 | 29,6 | 9,510673 | 0,4996 | 0,2656 |
| grob 1e-4 und warm | **100,4 s** | 1065 | 13,0 | 9,515454 | 0,4997 | 0,2671 |

**Faktor 1,63.** Die 163,9 s sind bereits mit dem schnelleren Brückenterm
gemessen; vor beiden Änderungen waren es 181,9 s.

**Der Entwurf ist nicht bitgleich, und das ist zu sagen.** Das Dichtefeld
weicht im Mittel um 0,0037 ab, im Höchstfall um 0,3604, und **69 von 15.741
Zellen** weichen um mehr als 0,1 ab. Das ist kein Fehler, sondern ein
anderer Weg durch dieselbe Landschaft: Die Nachgiebigkeit unterscheidet sich
um 0,05 Prozent, der Volumenanteil um 0,0001. Zum Vergleich steht weiter
oben im Arbeitsstand, dass zwischen einem 150er- und einem 250er-Lauf
0,36 Prozent liegen -- die Streuung des Verfahrens selbst ist also größer
als das, was die Lockerung hinzufügt.

**Wo die Lockerung ausdrücklich nicht hinreicht:**

- `nachrechnung.py` und `planer.py` fordern keine Toleranz an und rechnen
  damit weiter auf `STANDARD_TOLERANZ`. Zwei Tests in
  `test_suchtoleranz.py` lesen den Quelltext dieser Module und schlagen an,
  wenn dort je `SUCHTOLERANZ` auftaucht. Was im Bericht steht, soll nicht so
  grob sein wie die Suche
- `baue_funktionale` bleibt voreingestellt scharf (`suche_grob=False`). Wer
  es unmittelbar aufruft, prüft meist etwas, und ein Differenzenquotient auf
  einer bis 1e-4 gelösten Gleichung misst das Rauschen des Lösers statt der
  Ableitung. Nur `fuehre_lauf_aus` schaltet es ein

**Warum 1e-4 und nicht 1e-2** (gemessen nochmals ein Drittel schneller): Der
Abstand zur geprüften Genauigkeit wären vier Größenordnungen, und das
Residuum läge nur noch eine Stelle unter dem, was die Spannungsauswertung
tragen muss. Der Gewinn rechtfertigt das nicht.

**Der Warmstart** sitzt bei `Funktionale`, nicht beim Löser: Der wird je
Iteration neu gebaut, weil die Matrix sich geändert hat. Die Marke
unterscheidet den Zustand eines Lastfalls von der adjungierten Aufgabe der
Festigkeitsbedingung -- beide zu verwechseln wäre schlimmer als gar kein
Startwert.

2099 Tests grün (2080 vorher, 19 neue), ruff sauber.

### Der Rückwärtsweg des Überhangfilters (25.10.2026)

Nach der Durchsicht von außen und der Korrektur der Messung (siehe unten)
war klar: Die Kette ist rund 41 Prozent einer Iteration, nicht 9 Prozent.
Drei Versuche, davon zwei verworfen.

**Zuerst die Messung berichtigt.** Das bisherige Messskript fuhr einmal
vorwärts und **einmal** rückwärts. Eine echte Iteration mit
Festigkeitsbedingung geht dreimal rückwärts: Nachgiebigkeit, Festigkeit
und Volumen. Dazu war die Annahme falsch, der Volumenweg ende vor dem
Überhangfilter -- `stufe_volumen` liefert die **vorletzte** Stufe, und das
ist der Filter selbst; nur die Zonenmaske fällt heraus.

| je Iteration bei 1 mm | vorher gemeldet | tatsächlich |
|---|---|---|
| Kette | 15,6 s | **43,1 s** |

**Verworfen 1: Den Durchlauf nur zwischenspeichern reichte nicht.**
`_durchlauf` lief viermal je Iteration (einmal vorwärts, einmal je
Rückwärtsgang) und kostete 9,3 s, davon 7,0 s doppelt. Gemerkt wird jetzt
der letzte Durchlauf samt der Stelle, an der er gilt -- Memoisierung einer
reinen Funktion. **43,1 auf 34,0 s, Faktor 1,27.** Verglichen wird auf
Gleichheit, nicht auf Nähe: Mit einer Toleranz bekäme ein
Differenzenquotient mit Schrittweite 1e-6 zweimal dasselbe Ergebnis.

**Verworfen 2: Zurückstreuen ohne Zwischenfeld brachte nichts.** Die
Annahme war, die rund 750 kleinen Feldanlagen je Richtung und Schicht
seien der Engpass. Umgesetzt und bitgleich (0 von 2457 Werten ungleich
über zwölf Fälle), aber im A/B im selben Prozess:

| | alt | neu | |
|---|---|---|---|
| 3 mm | 54 ms | 53 ms | 1,03x |
| 1 mm | 14.411 ms | 14.268 ms | **1,01x** |

Nicht die Feldanlagen kosten, sondern die Potenz `**39` je Element -- und
die rechnen beide Fassungen gleich oft. **Zurückgenommen.** Die Regel
"ohne Vorher-Nachher-Zahl keine Optimierung" gilt auch umgekehrt: Mit
einer Zahl, die nichts zeigt, bleibt die Änderung draußen.

**Verworfen 3: Nebenläufig rechnen lohnt nicht.** Gemessen am
Rückwärtsgang:

| | ein Faden | 2 Fäden | 4 Fäden | 12 Fäden |
|---|---|---|---|---|
| 3 mm | 53 ms | 80 ms (0,66x) | 100 ms (0,53x) | 126 ms (0,42x) |
| 1 mm | 13.860 ms | **9.122 ms (1,52x)** | 9.643 ms (1,44x) | 11.065 ms (1,25x) |

Die Abweichung durch die andere Summationsreihenfolge liegt bei 3,8e-16,
wäre also unbedenklich. Aber 1,52x nur bei feinem Netz, und bei 3 mm wird
es doppelt so langsam -- das bräuchte einen größenabhängigen Schwellwert,
also eine neue Konstante, und kostete die Bitgleichheit, für 1,13x auf den
ganzen Lauf. Nicht gemacht.

**Umgesetzt: mehrere Adjungierte in einem Gang.** Beim Messen der Fäden
fiel auf, **was im Rückwärtsgang eigentlich vom Adjungiertenvektor
abhängt**: nur eine Multiplikation und das Aufaddieren. Die
Brückenkandidaten, ihre Normierungen und sämtliche Potenzen
`(t / teiler)**(P-1)` sind für alle drei dieselben -- und das ist das
Teure.

| 1 mm, 318.087 Elemente | alt | neu | |
|---|---|---|---|
| vorwärts | 2.346 ms | 2.346 ms | |
| rückwärts, drei Gänge | 43.979 ms | **16.888 ms** | 2,60x |
| **Kette je Iteration** | **46.325 ms** | **19.234 ms** | **2,41x** |

**0 ungleiche Werte.** Dafür musste die **Klammerung** stehen bleiben:
`a * b * c` ist `(a * b) * c`, und wer den gemeinsamen Teil zu `b * c`
zusammenfasst, bekommt eine andere letzte Stelle -- derselbe Fallstrick
wie bei der Präfixsumme. Deshalb steht `nach_traeger * vor` weiter zuerst.

`backward_many` gibt es auf drei Ebenen: als Vorgabe in `Entwurfsstufe`
(schleift einfach, richtig für Filter und Projektion), überschrieben im
Überhangfilter, und in `Entwurfskette`, die die Aufträge verteilt und
verschiedene Einstiegsstufen zulässt. `Ueberhangfilter.backward` ist jetzt
der Sonderfall mit einem Eintrag -- die Herleitung steht an einer Stelle
(Lektion 27).

### Stand des Bauteils

| je Iteration bei 1 mm | Kette | FE | Summe |
|---|---|---|---|
| Ausgangslage | ~76 s | ~99 s | **175 s** |
| Brückenterm | 43 s | 99 s | 142 s |
| Suchtoleranz und Warmstart | 43 s | ~61 s | 104 s |
| Durchlauf gemerkt | 34 s | ~61 s | 95 s |
| **Mehrere Adjungierte** | **~14 s** | **~61 s** | **~75 s** |

Aus 7,3 Stunden sind rund 3,1 geworden. **Der Löser ist damit wieder der
größte Posten**, und die nächsten Schritte liegen dort.

### Offen, in dieser Reihenfolge

| Punkt | Begründung |
|---|---|
| ~~Festigkeit und Binarisierung für die Suchtoleranz vergleichen~~ **erledigt 25.10.2026, siehe unten** | Belegt sind bisher nur Nachgiebigkeit und Volumen. Lokale Spannungen können auf die 69 geänderten Zellen empfindlicher reagieren als die globale Nachgiebigkeit. Ohne das heißt der Befund: "kein Hinweis auf einen Fehler in Zielfunktion und Volumen", nicht "gleichwertig" |
| Was MMA bei 270.525 Variablen kostet | Nie gemessen; bisher ging die Zeit so überwiegend in den Löser, dass es nicht auffiel. Vor der MTOP-Planung zu klären |
| Weniger Ankerpaare | Der verbleibende Hebel im Filter, aber eine Konzeptfrage: Das Konzept verlangt **alle** Paare mit `(a+b)·|d|·h <= L` |
| MTOP | Als **eigener Genauigkeitsversuch** gegen den vollen 1-mm-Lauf, nicht als "dasselbe, nur schneller". Zu vergleichen: Nachgiebigkeit je Lastfall, Festigkeitsindex **und sein Ort**, Volumen, binarisierte Topologie, und das Ergebnis nach einer abschließenden feinen FE-Rechnung. Bei `d_min = 6 mm` und 3-mm-Elementen liegen nur zwei Elemente über der Mindestdicke -- Schublocking ist zu prüfen |

### Fehler 62: Der Löser würfelte, und niemand hat es gesehen

**Wie es aufgefallen ist.** Beim Nachholen der Festigkeitsprüfung für die
Suchtoleranz liefen zwei Durchgänge desselben Skripts mit derselben
Einstellung auseinander:

| | Durchgang 1 | Durchgang 2 |
|---|---|---|
| Iterationen | 113 | 114 |
| Nachgiebigkeit | 8,133350 | 8,133547 |

Gleiche Eingaben, gleicher Code. Damit war der Vergleich, den ich gerade
führte, wertlos -- ein Teil der gemessenen Abweichung kam nicht von der
Einstellung, sondern von nichts.

**Woher der Zufall kam.** `pyamg.smoothed_aggregation_solver` glättet die
Prolongation mit Jacobi und braucht dafür den Spektralradius.
`approximate_spectral_radius` schätzt ihn mit Lanczos und nimmt dazu laut
eigener Dokumentation "a random initial guess", wenn keiner übergeben
wird. Der geschätzte Radius schwankt, damit die Dämpfung, damit der ganze
weitere Weg.

Gemessen an einem eingespannten Quader, dreimal gelöst:

    ohne Keim   0,037691919403119493 / ...195 / ...542
    mit Keim    0,037691919403119473  (dreimal gleich)

**Warum aus 1e-16 zwei Prozent werden.** Das Abbruchkriterium liegt mit
5e-3 im Bereich seiner eigenen Schwankung -- `rms|dx|` endet bei 0,004 bis
0,005. Das stand seit dem 13.10.2026 als bekannte Empfindlichkeit in der
Vormerkliste ("Abbruchbedingung über mehrere Iterationen halten"). Eine
Iteration früher oder später zu stoppen macht aus dem Rundungsunterschied
einen sichtbaren.

**Nicht BLAS.** Der erste Verdacht war die Mehrfädigkeit der
Vektorbibliothek. Mit `OMP_NUM_THREADS=1` blieb die Streuung aber
bestehen; sie ist erst mit dem Keim verschwunden.

**Was daran falsch war, über die Streuung hinaus:**

- CLAUDE.md verlangt "Zufall nur mit festem Seed". Die Regel galt für den
  eigenen Code; hier hat eine Abhängigkeit sie unterlaufen
- Die Zusage der **bitgenauen Fortsetzung** war nie erfüllbar. Nicht
  einmal zwei durchgehende Läufe stimmten überein. Die Checkpoint-Tests
  haben es nicht gesehen, weil sie unterhalb von `GRENZE_DIREKT_NDOF`
  rechnen und damit den direkten Löser bekommen -- **dieselbe Lücke**, die
  zwei Stunden vorher schon beim Warmstart zugeschlagen hatte
- Alle bis dahin gemessenen Vergleichszahlen waren belastet: Wie viel der
  "0,05 Prozent" bei der Suchtoleranz von der Toleranz kam und wie viel
  vom Abbruchpunkt, ließ sich nicht trennen

**Behoben.** `LOESER_KEIM` wird vor dem Hierarchieaufbau gesetzt und der
Zustand der Zufallsquelle danach **zurückgegeben**. Dauerhaft umzustellen
wäre ein Eingriff in den Zufall des Aufrufers und gegen die Konzeptregel
reiner Funktionen; zwei Tests prüfen, dass nichts nach außen dringt.
`NPY002` ist dort begründet abgeschaltet: Ruff verlangt zu Recht einen
eigenen `Generator`, aber pyamg greift auf die alte globale Quelle zu, und
ein eigener Generator bliebe wirkungslos.

Nachgemessen, dreimal derselbe Lauf: **Spanne 0,00 Prozent, Dichtefeld
bitgleich** -- vorher 1,2e-10 Prozent scharf und 5,0e-06 Prozent grob.

**Lektion.** Zwei Durchläufe desselben Versuchs sind kein Luxus. Ohne den
zweiten hätte ich die Streuung des Verfahrens der Änderung zugeschrieben,
die ich gerade prüfte -- und zwar in die Richtung, die mir recht gegeben
hätte. Bei jeder Messung, die zwei Einstellungen vergleicht, gehört die
Wiederholung derselben Einstellung dazu.

### Die Suchtoleranz, an der Festigkeit geprüft (25.10.2026)

Die offene Zusage aus dem Commit `73f2fff`: Belegt waren bisher nur
Nachgiebigkeit und Volumen. Lokale Spannungen können auf geänderte Zellen
empfindlicher reagieren, und das Urteil "hält / hält nicht" hängt an
ihnen.

Geprüft am **binarisierten** Ergebnis mit derselben Schwelle wie das
exportierte Netz, Bauteil aus `examples` bei 3 mm, jeweils bis zur
Konvergenz. Verglichen werden Auslastung, führende Mode, **Ort** der
Spitze und wie viele Zellen die Binarisierung anders entscheidet.

| Last | Auslastung | lockere Suche gegen scharf |
|---|---|---|
| 100 N | 0,027 | +0,17 %, gleiche Mode, Ort 0,00 mm, 37 Zellen |
| 1200 N | 0,32 | +0,19 %, gleiche Mode, Ort 0,00 mm, 35 Zellen |
| 3000 N | 0,79 | **+4,62 %, andere Mode, Ort 39,9 mm, 555 Zellen** |

**Dazwischen lag ein Fehlschluss von mir.** Nach der 3000-N-Messung hatte
ich die Abweichung der Suchtoleranz zugeschrieben und empfohlen, knapp
ausgelegte Bauteile nicht mit ihr zu rechnen. Die Toleranzreihe widerlegt
das:

| Fall | Toleranz | Auslastung | Abw. | Mode | Ortabstand |
|---|---|---|---|---|---|
| scharf (Bezug) | 1e-8 | 0,792455 | -- | zug_eben | -- |
| **scharf + warm** | **1e-8** | 0,829149 | **+4,63 %** | **schub** | 17,2 mm |
| 1e-6, kalt | 1e-6 | 0,802789 | +1,30 % | schub | 15,3 mm |
| 1e-6 + warm | 1e-6 | 0,810136 | +2,23 % | zug_eben | 0,00 mm |
| 1e-5 + warm | 1e-5 | 0,851995 | +7,51 % | schub | 37,2 mm |
| 1e-4, kalt | 1e-4 | 0,814016 | +2,72 % | schub | 37,2 mm |
| 1e-4 + warm | 1e-4 | 0,829051 | +4,62 % | schub | 39,9 mm |

Die Werte streuen, sie laufen nicht: 1e-6 liegt bei +2,2 Prozent, 1e-5 bei
+7,5, 1e-4 bei +4,6. Entscheidend ist die zweite Zeile -- ein **Warmstart
bei 1e-8**, eine Störung im Rundungsbereich, verschiebt das Ergebnis
genauso weit wie die lockere Toleranz.

### Befund: am Rand der Zulässigkeit ist das Ergebnis nicht robust

Bei 3000 N reicht der Auslastungsbereich bis 1,15, `mit_wechselwirkung`
liegt über 1, und MMAs Unteroptimierer läuft in seine Iterationsgrenze
(`itt = 400`). Die Festigkeitsbedingung ist dort kaum noch erfüllbar, die
Aufgabe steht am Rand des Zulässigen -- und **jede** numerische Störung
führt in ein anderes lokales Optimum, mit anderem Versagensmode und
anderer kritischer Stelle.

Das ist eine Eigenschaft der Methode, nicht der Suchtoleranz. Aufgefallen
ist sie nur, weil hier zum ersten Mal zweimal mit leicht verschiedenen
Einstellungen gerechnet wurde.

**Für den Nutzer heißt das:** Weist der Bericht eine Auslastung nahe 1
aus, ist der **Ort** der kritischen Stelle nicht belastbar -- der Wert
eher. Ob das in den Bericht gehört, ist eine Konzeptfrage und
vorgemerkt.

### Was die Zusage nun trägt

- Wo die Aufgabe gutartig ist (Auslastung 0,027 und 0,32): Mode, Ort und
  Auslastung stimmen überein, die Abweichung liegt unter einem Prozent und
  **unterhalb dessen, was ein Warmstart bei 1e-8 erzeugt**. Die
  Voreinstellung `suche_grob=True` bleibt
- Wo sie es nicht ist: Keine Einstellung liefert ein robustes Ergebnis.
  Das ist kein Grund gegen die lockere Suche, sondern einer für eine
  Warnung im Bericht
- Gemessen wurde an **einem** Bauteil bei 3 mm. Für 1 mm und 150
  Iterationen bleibt es eine Annahme

**Geschwindigkeit nebenbei, bis zur Konvergenz statt über feste 40
Iterationen:** 554 auf 241 s bei 1200 N, also **2,30x** -- mehr als die
1,63x, die über eine feste Iterationszahl gemessen worden waren.

### Lektion 63: Eine harmlose Störung als Maßstab danebenstellen

Zwei Einstellungen zu vergleichen sagt nichts, solange nicht daneben
steht, wie weit die Methode ohnehin streut. Der Maßstab dafür ist eine
Störung, die niemand für bedeutsam hielte -- hier der Warmstart bei
1e-8. Ohne sie hätte ich der Suchtoleranz zugeschrieben, was die Aufgabe
selbst tut, und eine richtige Änderung aus falschem Grund
zurückgenommen.

Dieselbe Lektion in anderer Form wie zwei Stunden vorher bei Fehler 62
(dort: denselben Lauf zweimal fahren). Beide Male ging es um dieselbe
Frage: **Womit wird verglichen?**

### Offen, in dieser Reihenfolge

| Punkt | Begründung |
|---|---|
| Warnung in den Bericht, wenn die Auslastung nahe 1 liegt | Konzeptfrage. Der Ort der kritischen Stelle ist dort nicht belastbar, und der Bericht sagt es nicht |
| Abbruchkriterium über mehrere Iterationen halten | Stand schon seit dem 13.10.2026 in der Liste. Fehler 62 hat gezeigt, was daran hängt: Es macht aus 1e-16 zwei Prozent |
| Was MMA bei 270.525 Variablen kostet | Vor der MTOP-Planung zu klären |
| Weniger Ankerpaare | Konzeptfrage; das Konzept verlangt alle Paare |
| MTOP | Als eigener Genauigkeitsversuch gegen den vollen 1-mm-Lauf |

### Die AMG-Hierarchie ueber mehrere Entwurfsschritte halten (25.10.2026)

Der Aufbau kostet bei 1 mm **20,75 s von 80,3 s** je Iteration, obwohl
sich die Dichten zwischen zwei Entwurfsschritten kaum aendern. Frueher
bei 2 mm gemessen und als zu klein verworfen (netto 1,2x) -- bei 1 mm
ist es absolut viel mehr.

Gemessen am Bauteil aus , 318.087 Elemente, 8 Iterationen:

| | Zeit | je Iteration | Nachgiebigkeit |
|---|---|---|---|
| ohne Halten | 670,3 s | 83,78 s | 8,258034 |
| **mit Halten** | **585,8 s** | **73,22 s** | 8,258033 |

**Faktor 1,14**, Dichtefeld hoechstens 1,1e-4 daneben.

**Mehr ist nicht drin, und das ist rechnerisch einsichtig.** Mit Aufbau
20,75 s und CG samt Adjungierten 41,6 s bei 27 Krylov-Iterationen:

| Haltedauer | Aufbau je Iteration | CG waechst auf | Summe |
|---|---|---|---|
| 1 (vorher) | 20,75 s | 27 | 62,4 s |
| 3 | 5,19 s | ~29 | 50,1 s |
| **5** | **3,46 s** | **~31** | **51,3 s** |
| 10 | 1,89 s | ~34 | 54,3 s |

Die Krylov-Zahl waechst ungefaehr so schnell, wie der gesparte Aufbau
einbringt. `HOECHSTALTER = 5`, weil die Alterung dort noch gemessen ist.

**Die Falle, und sie hat beim ersten Versuch zugeschlagen:**
`hierarchie.solve(b)` loest gegen die Matrix, aus der die Hierarchie
gebaut wurde -- die **alte**. Residuum 1,5. Eine gehaltene Hierarchie
geht deshalb nur als `M` in `scipy.sparse.linalg.cg`; geloest wird gegen
die aktuelle Matrix. Die Sicherheit liegt aber nicht in der
Neuaufbauregel, sondern in der Pruefung des echten Residuums, die es
schon gab: Eine zu alte Hierarchie macht die Rechnung langsam, nicht
falsch.

Unterhalb von `GRENZE_DIREKT_NDOF` greift es nicht -- dort waehlt
 die direkte Zerlegung. Daran habe ich diesmal von
vornherein gedacht; zwei Fehler an einem Tag haben gelehrt, dass die
Testbasis fast ganz in diesem Bereich liegt.

### Stand des Bauteils (1 mm, 318.087 Elemente)

| | je Iteration |
|---|---|
| Ausgangslage | 175 s |
| Brueckenterm | 142 s |
| Suchtoleranz und Warmstart | 104 s |
| Durchlauf gemerkt | 95 s |
| Drei Adjungierte in einem Gang | 83,8 s |
| **Hierarchie halten** | **73,2 s** |

**Faktor 2,39.** Bei 135 Iterationen: aus 6,6 Stunden werden 2,7.

### Fehler 64: Der Nachweis war bei 1 mm gar nicht durchfuehrbar (26.10.2026)

Vermutet hatte ich, die Nachlaufphasen haengen am STL und blieben bei
1 mm ungefaehr gleich. Eine Durchsicht von aussen hat darauf gezeigt,
dass `am_netz.py` die Tetraedergroesse aus der Voxelkante ableitete:
`groesse = ELEMENTFAKTOR * h` mit `ELEMENTFAKTOR = 1.0`.

Nachgemessen am selben STL (aus einem 3-mm-Lauf), nur die Elementgroesse
veraendert -- und diesmal **mit dem Festigkeitsindex**, den die alte
Messung nicht geprueft hatte:

| Elementgroesse | Tetraeder | Zeit | Nachgiebigkeit | Auslastung |
|---|---|---|---|---|
| 0,75 mm | -- | -- | **Speicher erschoepft (8,76 GiB)** | -- |
| 1,00 mm | 526.733 | 1.033 s | **Speicher erschoepft** | -- |
| 1,25 mm | -- | 450 s | **Speicher erschoepft** | -- |
| 1,50 mm | 155.397 | 4.902 s | 8,0030 | 0,03801 |
| 2,00 mm | 81.812 | 841 s | 8,0207 (+0,22 %) | 0,03804 (+0,09 %) |
| 3,00 mm | 59.494 | 405 s | 8,0120 (+0,11 %) | 0,03791 (-0,27 %) |
| 4,00 mm | -- | 387 s | 8,0191 (+0,20 %) | 0,03791 (-0,25 %) |

**Zwei Befunde, und der zweite ist der schwerere:**

1. Die Genauigkeit ist von 1,5 bis 4 mm flach -- in Steifigkeit **und**
   Festigkeit. Feiner bringt nichts.
2. Bei 1 mm ist der Nachweis **nicht durchfuehrbar**. `skfem.solve`
   nimmt ohne Argument SuperLU, also eine direkte Zerlegung, und die
   sprengt mit 24 GB RAM den Speicher ("Out of memory during gssv").

Ein Lauf mit 1 mm Voxelkante waere also nach drei Stunden Rechnen am
Nachweis gescheitert -- nicht mit einer Genauigkeitswarnung, sondern
mit "Unable to allocate". Aufgefallen ist es nie, weil noch niemand bei
1 mm bis zum Nachweis durchgelaufen ist.

**Was daran besonders aergerlich ist:** Die Begruendung der Konstanten
sagte das Richtige und der Code das Gegenteil. "2 mm und 1,5 mm geben
21,86 und 21,90 N*mm -- 0,2 Prozent auseinander. Die Voxelkante genuegt
also; feiner kostet nur Zeit." Das ist eine Aussage ueber eine
**Obergrenze**. Daraus war eine Kopplung geworden, die bei feinem
Entwurf genau das tut, was der Satz ausschliesst.

**Behoben.** `NACHWEIS_MINDESTKANTE_MM = 2.0` und
`nachweisnetzgroesse(voxelkante, mindestkante)` mit zwei Regeln: nie
feiner als die Mindestkante (darueber entscheidet die gemessene
Genauigkeit, nicht das Entwurfsgitter), nie groeber als das
Entwurfsgitter (was das Voxelmodell nicht aufloest, steht auch im Netz
nicht). Gewaehlt sind 2,0 und nicht die billigeren 3 oder 4, weil an
**einem** Bauteil gemessen wurde, dessen duennste Richtung 25 mm misst.

Zwei Tests halten es fest: dass `ELEMENTFAKTOR` nicht zurueckkommt und
dass im Quelltext nirgends wieder `elementfaktor * h` steht -- beide mit
der Begruendung im Fehlertext.

**Ein verdeckter Begriffsfehler kam dabei heraus.** `h` diente an zwei
Stellen fuer zwei verschiedene Dinge: als Toleranz, mit der Lager und
Lasten auf dem Netz gesucht werden, und als Tetraederkante. Solange
beides dieselbe Zahl war, fiel nicht auf, dass es zwei Begriffe sind;
erst das Entkoppeln des einen brach den anderen.

**Offen und vorgemerkt:** Der Nachweis rechnet mit SuperLU. Das ist die
eigentliche Speicherwand; ein iterativer Loeser wuerde sie beseitigen
und waere schneller. Dagegen steht, dass der Nachweis ein
**unabhaengiger** Weg sein soll -- die Unabhaengigkeit liegt zwar in der
Diskretisierung (Tetraeder statt Hexaeder, quadratisch statt linear)
und nicht im Gleichungsloeser, aber das ist eine Konzeptfrage.

### Lektion 65: Ruff zuerst, allein, und die Ausgabe lesen

Beim Entkoppeln hatte ich `h = aufgabe.gitter.h_mm` entfernt, obwohl
`h` weiter unten dreimal gebraucht wird. Ruff meldete drei F821 --
**bevor** die sieben Minuten Testreihe losliefen. Ich hatte beides in
einen Hintergrundbefehl gehaengt und auf die Testzahl am Ende gewartet;
die Ruff-Zeile ging dabei unter. Zehn Sekunden haetten gereicht.

Statische Pruefung und Testreihe gehoeren nicht in denselben Aufruf.

### Der 1-mm-Lauf, zum ersten Mal ganz durchgelaufen (26.10.2026)

Der Bezugslauf (120 Iterationen, 1 mm, 318.087 Elemente) war der erste
vollständige Durchlauf bei der Auflösung, die das Druckerprofil des Nutzers
erzwingt. Er hat drei Dinge gezeigt, die bei 3 mm nie auffallen.

**Fehler 65: Eine veraltete Hierarchie tötete den Lauf.** Der
`Vorkonditionierer` (1497a12) hält die AMG-Hierarchie über mehrere
Entwurfsschritte. Die Regel "bei steigender Krylov-Zahl neu bauen" greift aber
erst **nach** dem Lösen, und das Lösen selbst kann scheitern, wenn der Entwurf
springt. Aufgefallen bei der Kreuzbewertung zweier Entwürfe, die sich in
12 Prozent der Zellen unterscheiden: Residuum 10,55 nach 2000 Iterationen,
Abbruch -- mit der irreführenden Meldung "freischwebende Materialinseln".
Behoben (205cfec): Scheitert der gehaltene Weg, wird einmal mit frischer
Hierarchie gegen dieselbe Matrix wiederholt; scheitert auch der frische, bleibt
der Fehler.

**Fehler 66: Der Nachweis am fertigen Netz scheiterte bei 1 mm, und die erste
Behebung war nur ein Drittel.** Das Urteil lautete "unvollständig". Eine Kette
von drei Ursachen, jede verdeckte die nächste:

1. Das Nachweisnetz folgte der Voxelkante und lief bei 1 mm in den Speicher
   (b002a96, entkoppelt)
2. Auch danach bestimmte die Oberfläche die Netzgröße: `vernetze_tetraeder`
   übernimmt sie unverändert als Haut, bei 243.626 Dreiecken von 0,64 mm
3. Ein fast aufeinanderliegendes Dreieckspaar (Winkel 4,99e-4 Grad) wird von
   Gmsh abgelehnt: "Invalid boundary mesh (overlapping facets)"

Das STL selbst war in Ordnung (wasserdicht, mannigfaltig, ein Körper, positives
Volumen). Zwei Wege wurden erprobt und verworfen: Die Toleranz lockern
(`Mesh.AngleToleranceFacetOverlap`; Gmsh brauchte danach über 25 Minuten) und
die Oberfläche in Gmsh neu vernetzen (`ClassifySurfaces`; scheitert an
Sliver-Dreiecken, kleinster Gütewert 1e-11).

Behoben (e8f6b70) mit quadrischer Vergröberung vor dem Füllen (VTK direkt,
Volumenerhaltung an; als Abhängigkeit vom Nutzer gewählt):

| Dreiecke | Volumen | Gmsh |
|---|---|---|
| 243.626 | 140.082,2 mm^3 | scheitert |
| 24.866 | -0,011 % | 102.095 Tetraeder |

Die Zielzahl folgt aus Fläche und Nachweiskante (ein Dreieck der Kante L hat
die Fläche wurzel(3)/4 L^2); ein Netz bis zum 1,5-fachen bleibt unberührt, der
3-mm-Entwurf also auch. Am echten Fall bewiesen: Der Nachweis läuft durch, mit
480.135 Freiheitsgraden in **3.103 s** (neben einer Testreihe gemessen).

**Offen:** Der Nachweis braucht bei 1 mm gut 50 Minuten. Der direkte Löser
wächst schneller als linear. Ein iterativer Löser würde das beseitigen, nähme
dem Nachweis aber ein Stück Unabhängigkeit -- eine Konzeptfrage.

**Die Festigkeitsbedingung war im Bezugslauf nie aktiv** (Auslastung 0,047, der
volle Entwurfsraum 0,041). Der Teil des Nutzers ist bei 100 N weit
überdimensioniert; das ist für die Beurteilung der Varianten unten wichtig.

### Ganzzahlige Potenzen im Rückwärtsweg (bd9b5af)

Bei Schicht-großen Feldern (4.131 Zellen) braucht `x**39` 68,7 us, die
Rechnung durch Multiplikation 18,0 us (3,8x); bei großen Feldern bleiben 1,2x.
Am 1-mm-Teil: Rückwärtsweg mit zwei Adjungierten 15,05 s auf 8,47 s (1,78x),
relative Abweichung 7e-16. **Nicht bitgleich**, und nur in den Ableitungen
benutzt; die Vorwärtsrechnung bleibt bei `**`.

Der Unterschied zur verworfenen Präfixsumme: Dort zog man große Zahlen von
großen ab und löschte die kleinen Beiträge aus. Hier multipliziert man nur
positive Faktoren.

### Versuchszweig `versuch/tetraeder`: Entwurf auf Voxeln, FE auf Tetraedern

Variante B. Die Entwurfsvariablen, die Dichtekette und der Überhangfilter
bleiben auf dem Voxelgitter -- der Filter rechnet in Schichten und braucht ein
strukturiertes Gitter. Nur die FE-Rechnung läuft auf einem körperangepassten
Tetraedernetz mit quadratischen Ansätzen.

Gebaut, jeweils mit Tests: `design/tetabbildung.py` (vier Stützpunkte je
Tetraeder, Mittelung der Steifigkeit statt der Dichte, Rückrichtung exakt),
`fem/tetoperator.py` (Elementmatrizen einmal, je Iteration nur die
Skalierung; skfem braucht 91 bis 318 s je Zusammenbau),
`optimize/tetfunktionale.py` (erbt Kette, Volumen, Ableitungen; ersetzt nur
`_zustand`). skfem liefert die Elementdaten als (Spalte, Zeile, Element), nicht
(Zeile, Spalte, Element) -- gemessen, indem alle sechs Achsenfolgen gegen die
Indexlisten gehalten wurden; der Aufbau prüft es bei jedem Start.

**Messungen, Kragbalken** (Volumenlast, Bezug Tet P2 1 mm, gegengeprüft mit
Voxel 0,5 mm: 0,15 % in c, 2,4 % in sigma):

| | Freiheitsgrade | Fehler c | Fehler sigma |
|---|---|---|---|
| Voxel 1,0 mm (heute) | 30.927 | -0,75 % | **-8,3 %** |
| Tet P1 2,0 mm | 4.269 | -9,3 % | +17,3 % |
| **Tet P2 3,0 mm** | **10.368** | **-0,5 %** | **+3,4 %** |

P1 scheidet aus. P2 bei 3 mm schlägt das Voxelgitter bei 1 mm mit einem Drittel
der Freiheitsgrade. **Nebenbefund:** Das Voxelgitter unterschätzt die
Randspannung bei 1 mm um etwa 8 %, zur unsicheren Seite -- der
Elementmittelpunkt liegt ein halbes Element unter der Oberfläche. Der Balken
liegt genau auf dem Gitter; die Randtreppe ist damit nicht mitgemessen.

**Ein Fehler in meiner Rechnung:** Ich hatte gesagt, ein 2-mm-Tetraeder decke
acht Voxel ab (mit dem Würfelvolumen gerechnet). Am Bauteil sind es rund 2
Voxel je Tetraeder bei 2 mm und rund 6 bei 3 mm (318.087 Voxel gegen 161.994
und 53.802 Tetraeder).

**Zeit je Iteration, 1 mm, ohne Festigkeit, neben dem Bezugslauf gemessen:**

| | A: Voxel-FE | B: Tetraeder-FE (P2, 3 mm) |
|---|---|---|
| Median | 74,9 s | 30,1 s |
| mit schnellerer Kette, Aufschlüsselung | | 16,9 s (Kette rückwärts 50 %, CG 33 %, vorwärts 13 %) |

Bei B ist der Löser nur noch ein Viertel der Iteration; vorher war er bei A
78 %. Die absoluten Zahlen sind durch meine Parallelrechnungen verfälscht
(zwei Stillstände von 24 und 36 Minuten im Bezugslauf, vermutlich
Speicherdruck), das Verhältnis ist belastbarer.

**Ganzer Lauf bis zur Konvergenz:** B 119 Iterationen, c 8,7958; A 120
Iterationen, c 8,8049. Bei Iteration 107 liegen sie 0,03 % auseinander. Bei
Iteration 50, wo beta von 2 auf 4 springt, schlägt B für eine Iteration um 54 %
aus, A um 5 % -- beide sind nach einer Iteration wieder gleich. Meine
Vermutung (ungeprüft): B reagiert empfindlicher, wenn die Projektion
Strukturen unterhalb der Tetraedergröße kippt.

**Die Entwürfe sind verschieden:** 12,3 % der Zellen unterscheiden sich
(Überdeckung 75,4 %), bei praktisch gleichem Volumen.

**Kreuzbewertung** (jeder Entwurf in jedem Modell):

| | Voxel-FE | Tetraeder-FE |
|---|---|---|
| Entwurf A | 8,80485 | 9,12782 |
| Entwurf B | 8,92544 | 8,79481 |
| B gegen A | +1,37 % | **-3,65 %** |

Jeder Entwurf ist in seinem eigenen Modell besser, B gewinnt mehr. Welches
Modell der Wirklichkeit näher liegt, entscheidet erst ein dritter
Schiedsrichter: der Nachweis am fertigen Netz, auf beide Teile angewandt.
**Stand: Entwurf A gerechnet (c 8,137 N*mm, Auslastung 0,171), Entwurf B
läuft.** Die Zahl 8,137 ist nicht mit 8,805 vergleichbar: Der Nachweis rechnet
das fertige binarisierte Teil, die Optimierung das SIMP-Dichtefeld.

**Noch nicht angeschlossen:** die Festigkeitsbedingung auf dem Tetraedernetz.
Für das Teil des Nutzers bei 100 N unerheblich (Auslastung 0,047); für ein
knapp ausgelegtes nicht. Dafür fehlen die Spannungen als lineare Abbildung der
Verschiebung, die Normierung und die Ableitung durch die Abbildung -- ein
halber Tag mit eigenen Gradiententests.

### Lektionen aus diesem Abschnitt

**Eine Behebung gilt erst, wenn der Fall läuft, der gescheitert ist.** Die
Entkopplung des Nachweisnetzes (b002a96) hatte ich als vollständig gemeldet;
sie war ein Drittel. Erst der echte 1-mm-Lauf hat die beiden anderen Ursachen
gezeigt.

**Jede Sparmaßnahme, die etwas wiederverwendet, braucht von Anfang an einen
Test für den Fall, dass die Wiederverwendung nicht trägt.** Das war das vierte
Mal an einem Tag (Warmstart im Checkpoint, würfelnder Löser, würfelnder
Abbruchpunkt, jetzt die gehaltene Hierarchie): Ein Mechanismus, der im
Normalfall richtig und sparsam ist, wurde nur im Normalfall getestet.

**`ruff format` zusammen mit `ruff check`, jedes Mal.** Drei Dateien des
Grob-zu-fein-Bausteins waren unformatiert eingecheckt (2278a4b), zum zweiten
Mal an einem Tag.

### Nachweis bei 1 mm: wo die Zeit bleibt, und ein verworfener Löser (26.10.2026)

Gemessen mit `spikes/nachweis_phasen.py` am Netz des Bezugslaufs (Entwurf A,
102.095 Tetraeder, 480.135 Freiheitsgrade, Kante 2 mm):

| Phase | Zeit |
|---|---|
| Vergröbern, Gmsh, Netz lesen, Basis, Randbedingungen | ca. 40 s |
| Zusammenbau der Steifigkeitsmatrix (skfem) | ca. 190 s |
| Spannungen und Glättung | ca. 3 s |
| Lösen (SuperLU, direkt) | ca. 2.800 s |

**Verworfen: AMG-CG für den Nachweis.** Gebaut (`AmgLoeser` auf dem
kondensierten System, Starrkörpermoden als Nahnullraum, direkter Rückfall).
Gleiche Zahlen wie direkt (8,1371 N*mm, Auslastung 0,1710), aber 4.064 s im
Gesamtlauf (unter Last durch eine parallele Testsuite) und beim Einzelversuch
über eine Stunde allein für das Lösen, bei 10 GB Speicher. Smoothed
Aggregation passt schlecht zu quadratischen Tetraedern. Code und Tests wurden
wieder entfernt. Offene Alternative: P1-Vorkonditionierer für P2 (p-Mehrgitter),
ein eigener Baustein, **ungemessen**.

**Der einfachere Hebel, Kante 3 mm statt 2 mm** (`nachweis_1mm.py <stl> 3.0`):
32.037 Tetraeder, 159.732 Freiheitsgrade, **292 s statt 3.103 s**. Aber:
Nachgiebigkeit 8,3004 statt 8,1371 N*mm (+2,0 %), Auslastung **0,1104 statt
0,1710**. Welcher Wert näher an der Wahrheit liegt, ist nicht bekannt -- das
2-mm-Netz ist selbst nicht gegen ein feineres abgesichert. Der Standard
`NACHWEIS_MINDESTKANTE_MM = 2.0` bleibt unverändert, bis das geklärt ist.

### A und B gemeinsam nachgewiesen (26.10.2026)

Der unabhängige Nachweis liegt jetzt für beide Entwürfe vor (`nachweisA.txt`
und `nachweisB.txt`, jeweils Kante 2 mm). Er rechnet nicht nur das
Optimierungsmodell nach, sondern das tatsächlich exportierte Netz:

| | A: Voxel-FE | B: Tetraeder-FE |
|---|---|---|
| Nachgiebigkeit am fertigen Netz | 8,1371 N*mm | 8,1934 N*mm |
| Auslastung am fertigen Netz | 0,1710 | 0,0904 |
| Tetraeder | 102.095 | 103.035 |
| Freiheitsgrade | 480.135 | 491.955 |
| Zeit für den Nachweis | 3.103 s | 4.014 s |

Damit ist B am fertigen Netz **0,69 % weicher** als A. Die Optimierung war
deutlich schneller: Der Median einer Iteration lag bei 74,9 s für A und 30,1 s
für B; die vollständigen Läufe umfassten 120 beziehungsweise 119 Iterationen.

Die Auslastungen sind kein Rangbeweis: Die Topologien unterscheiden sich um
12,3 %. Außerdem war die Festigkeitsbedingung bei B in diesen Läufen noch nicht
angeschlossen. **B bleibt deshalb eine vielversprechende Versuchsvariante,
aber weder Standard noch freigegeben.**

### Festigkeitsbedingung für Variante B (27.10.2026)

Die Festigkeit ist jetzt angeschlossen: Spannungen und ihre Relaxierung werden
an denselben vier Stützpunkten je Tetraeder ausgewertet wie die Steifigkeit.
Zustand und Adjungierte benutzen dieselbe Matrix; die Ableitung geht über die
Stützpunktabbildung zurück auf die Voxel. Feste, leere und ausgenommene Zonen
werden dabei auf die Tetraeder übertragen. `mit_festigkeit=True` verbindet die
Bedingungen mit MMA, ohne den bisherigen Aufruf ohne Festigkeit zu ändern.

Ein Fehler im ersten Rückwärtsweg wurde durch die Adjungiertenidentität
gefunden: Der Stützpunktindex der Dichteskalierung war nicht mit dem von `C·B`
verknüpft, sodass 16 statt vier Indexkombinationen summiert wurden. Nach der
Korrektur bestehen neun gezielte Tests: Elementspannung, Adjungiertenidentität,
direkter und adjungierter Anteil einzeln, vollständiger Differenzenquotient,
zwei Lastfälle, feste und leere Zonen, Ausnahmemaske und Normierung sowie ein
MMA-Lauf mit Volumen- und Festigkeitsbedingung.

**Bemessener Lauf mit aktiver Bedingung.** Kragbalken 31 x 31 x 2 Voxel,
`h = 1 mm`, `d_min = 3 mm`, P2-Tetraeder auf demselben Quader. Die Bemassung
besteht beide Grenzen: `R_xy/H = 16,5 %` und `h/(d_min/3) = 1`. Ein Lauf ohne
Festigkeit bei 8 N ergab die höchste Auslastung 0,16351853. Wegen der linearen
Lastskalierung wurden Bezugslast und Nachgiebigkeit auf 63,60135454 N beziehungsweise
2,00538672 N*mm umgerechnet; die höchste Auslastung ohne Bedingung ist damit 1,30.

| 150 Iterationen höchstens | ohne Festigkeit | mit Festigkeit |
|---|---:|---:|
| Iterationen | 135 | 142 |
| Nachgiebigkeit | 2,00538672 N*mm | 15,93413214 N*mm |
| Volumenanteil | 0,3999942 | 0,3999952 |
| höchste Auslastung | 1,30000000 | 0,72425232 |
| `G` am Ende | -- | 0,72421343 |

Die Bedingung wird also tatsächlich von MMA verarbeitet und am Ende eingehalten.
Sie bleibt hier jedoch deutlich unter ihrer Schranke; die Nachgiebigkeit ist
rund **7,95-mal** so hoch. Das ist ein erfolgreicher Mechanismustest, aber
**kein guter Optimalitätsnachweis** und kein allgemein gültiger Aufpreis der
Festigkeitsbedingung. Das stark konservative Ergebnis muss bei der weiteren
Beurteilung von B mitgerechnet werden. Der echte B-Lauf mit dieser Bedingung
steht weiter unten; B wird nicht zum Standard.

### Nachweis mit 1,5 mm: durch Speicher blockiert (27.10.2026)

Der Referenzlauf aus Abschnitt "Nachweis bei 1 mm" wurde mit 1,5 mm wiederholt.
Die Oberfläche wurde von 243.626 auf 44.206 Dreiecke vergröbert (Volumenänderung
-0,003 %), Gmsh erzeugte 233.195 Tetraeder. Das P2-Modell hat 1.058.409
Freiheitsgrade; nach den Lagern bleiben 1.051.410, die Matrix hat 84.356.689
Nichtnullen. Der Zusammenbau dauerte 371,9 s. **SuperLU bricht die
Faktorisierung mit `MemoryError` ab**, sowohl mit dem bisherigen Aufruf als auch
mit `MMD_AT_PLUS_A` und `diag_pivot_thresh=0`. Es gibt deshalb keinen
Nachgiebigkeits- oder Auslastungswert bei 1,5 mm.

Zwei Alternativen wurden am vorhandenen 2-mm-Fall beziehungsweise an kleineren
Modellen geprüft und verworfen:

| Versuch | Ergebnis |
|---|---|
| P1-LU als Vorkonditionierer für P2-CG, mit Interpolation auf Seitenmitten | Nach 1.000 Iterationen Restfehler 3,466e+02; `c = 4,80045` statt 8,1371 N*mm -- nicht konvergiert |
| CalculiX C3D10, gleiches Netz und dieselben Randbedingungen | Bereits ein einzelnes C3D4-Element ergibt bei CalculiX den doppelten Betrag mit umgekehrtem Vorzeichen gegenüber scikit-fem; ungültig |

Die P1-Interpolation selbst wurde vorher an einem linearen Verschiebungsfeld
geprüft (Fehler 2,8e-17). Die CalculiX-Elementorientierung wurde ebenfalls
geprüft; nach dem Umdrehen negativ orientierter Tetraeder gab es keinen
Jacobian-Fehler mehr, aber die Lösung blieb falsch. Diese Läufe sind **keine
Nachweise** und werden nicht ins Programm übernommen.

Damit bleibt die Netzkonvergenz offen: 3 mm liefert 8,3004 N*mm und 0,1104,
2 mm 8,1371 N*mm und 0,1710; die feinere 1,5-mm-Stufe fehlt. Der Standard von
2 mm wird nicht geändert. Eine weitere Lösung braucht entweder mehr Speicher
oder einen separat validierten speicherschonenderen Löser, nicht eine Absenkung
der Genauigkeitsanforderung.

### Echter B-Lauf mit Festigkeitsbedingung (27.10.2026)

Dasselbe Bauteil wie im bisherigen A/B-Vergleich wurde nun mit `mit_festigkeit`
gerechnet: 1 mm Entwurfsvoxel, 3 mm P2-Tetraeder, 100 N. Der Lauf konvergierte
nach 125 Iterationen in 6.116 s (48,9 s je Iteration im Mittel). Die
Festigkeitsbedingung ist am Ende mit `G = 0,04727` weit unter der Schranke;
sie verändert dieses Bauteil daher kaum, wird aber trotzdem je Iteration
ausgewertet.

| | B ohne Festigkeit | B mit Festigkeit |
|---|---:|---:|
| Iterationen | 119 | 125 |
| Nachgiebigkeit am gespeicherten Endentwurf | 8,79480979 N*mm | 8,79077181 N*mm |
| relative Änderung | -- | -0,0459 % |
| binarisierte Zellen verschieden | -- | 0,7639 % |
| Überdeckung der binarisierten Topologie | -- | 98,2757 % |

Die Zeitangaben sind nicht gleich konvergiert vergleichbar: Der alte Lauf hatte
30,1 s je Iteration im Median, der neue 48,9 s im Mittel und zusätzlich einige
Ausreißer durch andere Rechenlast. Fest steht nur, dass die zusätzliche
Festigkeitsauswertung nicht kostenlos ist. Das Dichtefeld liegt als
`ergebnisse/tet_mit_festigkeit.npz`.

Damit ist der Festigkeitsanschluss auch am realen Lauf geprüft. Für dieses
Bauteil bleibt das Ergebnis praktisch unverändert. Das konservative Verhalten
im bemessenen Kragbalken und die fehlende 1,5-mm-Netzkonvergenz bleiben offen;
**B wird weiterhin nicht zum produktiven Standard erklärt.**

### Adaptiver Nachweis mit variablen Tetraederkanten (27.10.2026)

Ein räumliches Gmsh-Hintergrundfeld wurde gebaut (`validation/adaptive_netz.py`).
Eine 3-mm-Lösung liefert die Auslastung als Indikator; die Zielkante liegt zwischen
1 und 3 mm, mit glattem Übergang. Nur 10 % der groben Elemente erhalten die
kleinste Zielkante, der Median bleibt bei 3 mm. Die 37 gezielten Tests des
Größenfelds und der Gmsh-Integration bestehen. Degenerierte Tetraeder werden vor
dem FE-Aufbau abgelehnt.

**Der zunächst gewünschte Weg mit durchgehend 1-mm-Haut scheitert weiterhin.**
Das adaptive Netz hat 198.884 Tetraeder und 1.103.751 Freiheitsgrade. Zusätzlich
treten degenerierte Elemente auf; SuperLU bricht danach mit `MemoryError` ab.
`ClassifySurfaces` kann auch die verbesserte 2-mm-Haut nicht neu parametrisieren
("Wrong topology of boundary mesh for parametrization").

Als kontrollierter Zwischenschritt wurde die **2-mm-Haut unverändert** gelassen
und nur das Volumen adaptiv mit 1 bis 3 mm vernetzt:

| | gleichmäßig 2 mm | 2-mm-Haut, Volumen 1–3 mm |
|---|---:|---:|
| Tetraeder | 102.095 | 61.049 (-40,2 %) |
| Freiheitsgrade | 480.135 | 318.651 (-33,6 %) |
| Matrixeinträge | -- | 23.306.671 |
| Nachgiebigkeit | 8,1371 N*mm | 8,2032373 N*mm (+0,813 %) |
| geglättete Auslastung | 0,1710 | 0,1680169 (-1,745 %) |
| SuperLU | 2.800 s (frühere Messung) | 598,4 s |

Die Zahlen erfüllen die vorher gesetzten Vergleichskriterien von 1 % in c und
5 % in der Auslastung. **Trotzdem ist das Netz nicht freigegeben:** Die
normierte Elementgüte liegt im Minimum bei 0,000007, im 1-%-Quantil bei 0,0174
und im Median bei 0,4574. Die längste Kante misst 99,4 mm. Einige sehr
langgestreckte Elemente bleiben also bestehen. Netgen-Optimierung verschlechtert
das Ergebnis zusätzlich auf c 8,5073 und Auslastung 0,0718 und wurde verworfen.

Damit ist gezeigt, dass variable Volumennetze Speicher und Modellgröße reduzieren
können. Nicht gelöst sind die adaptive Oberfläche und die schlechten Elemente.
Die Funktion und `spikes/nachweis_adaptiv.py` bleiben Versuchscode; der
produktive Nachweis bleibt bei gleichmäßigen 2 mm.

### Direkte Löser im Vergleich: SuperLU und PARDISO (27.10.2026)

`spikes/loeser_vergleich.py` legt Matrix und rechte Seite einmal ab und führt die
Löser nacheinander in getrennten Umgebungen aus. Die physische Auswertung bleibt
in `so`. PARDISO läuft in einem eigenen venv mit PyPI-MKL, CHOLMOD in einer
eigenen conda-Umgebung; die Projektumgebung wurde nicht verändert.

2-mm-Matrix: 102.095 Tetraeder, 480.135 Freiheitsgrade (476.148 frei),
37.407.181 Nichtnullen. Der Datensatzaufbau dauerte 257,5 s.

| | SuperLU | PARDISO |
|---|---:|---:|
| Faktorisierung | 2.849,97 s | in der Gesamtzeit enthalten |
| Lösen | 120,12 s | in der Gesamtzeit enthalten |
| Faktorisierung + Lösen | 2.970,09 s | **38,17 s** |
| Gesamtzeit einschließlich Matrix laden | 2.975,51 s | **40,38 s** |
| Spitzenspeicher | 21,97 GB | **9,18 GB** |
| relativer Restfehler | 3,59e-08 | 5,11e-09 |
| Nachgiebigkeit | 8,137096115 N*mm | 8,137096127 N*mm |
| Auslastung | 0,1710485142 | 0,1710485145 |

PARDISO ist damit bei praktisch gleichen Werten rund **74-mal schneller** und
braucht rund **58 % weniger Spitzenspeicher**. Das ist zunächst ein isolierter
Messbefund, noch keine produktive Integration.

**CHOLMOD verworfen:** Der Kleintest läuft mit `scikit-sparse 0.5.0`. Die
2-mm-Faktorisierung bricht sowohl mit Standard- als auch mit simplicialer
Zerlegung ohne Python-Fehlermeldung mit Code 127 ab (letztere nach 2.858 s). Es
gibt keinen Lösungsvektor und keine physische Bewertung; CHOLMOD wird nicht
verwendet. Der 1,5-mm-Test folgt mit PARDISO.

**PARDISO kommt mit 1,5 mm aus.** Dieselbe Matrix, bei der SuperLU mit
`MemoryError` abbricht, wird in 254,1 s gelöst (263,5 s einschließlich Laden)
mit 20,40 GB Spitzenspeicher. Der Restfehler ist 2,75e-08. Das Ergebnis:
233.195 Tetraeder, 1.058.409 Freiheitsgrade, 84.356.689 Nichtnullen,
c = 8,059225809 N*mm und Auslastung 0,142409522. Gegenüber 2 mm weicht c um
-0,957 % ab; die Auslastung weicht um -16,7 % ab. Die Nachgiebigkeit ist damit
nahe am 2-mm-Wert, aber die Spannungskonvergenz ist weiterhin nicht bewiesen.

**Auf der Voxelmatrix bleibt AMG besser.** Getestet wurde die echte
1-mm-Matrix aus dem gespeicherten Entwurf: 318.087 Voxel, 1.009.008
Freiheitsgrade und 78.759.360 Nichtnullen.

| | AMG | PARDISO |
|---|---:|---:|
| Lösen einschließlich Hierarchie | **127,26 s** | 624,96 s |
| Spitzenspeicher | **5,02 GB** | 19,74 GB |
| Krylov-Iterationen | 106 | -- |
| relativer Restfehler | 8,49e-09 | 6,61e-12 |
| Nachgiebigkeit | 8,915958715710 N*mm | 8,915958715711 N*mm |

AMG ist auf dieser Matrix rund **4,9-mal schneller** und braucht rund **75 %
weniger Speicher**. Die Nachgiebigkeit ist praktisch identisch. Konsequenz:
AMG bleibt der Löser der Voxeloptimierung; PARDISO ist der Kandidat für den
direkten Tetraeder-Nachweis. Eine produktive Integration ist noch nicht erfolgt.

### fTetWild als Gmsh-Alternative: gute Netze, andere FE-Werte (27.10.2026)

`pytetwild 0.4.2` lief in einem isolierten venv. Der Würfeltest bestand. Für den
Referenzvergleich wurde exakt dieselbe 2-mm-Haut wie beim Gmsh-Lauf verwendet
(24.866 Dreiecke, Volumenänderung -0,011 %), mit `optimize=True` und
`simplify=False`.

Die Netzqualität ist deutlich besser als bei den adaptiven Gmsh-Versuchen:
192.427 Tetraeder, keine degenerierten Elemente, minimale normierte Güte 0,1747,
Güte-Median 0,7446, längste Kante 3,88 mm. Die Volumenabweichung zur Eingabehaut
ist +0,0423 %. Die Vernetzung dauerte 124,8 s bei 0,67 GB Spitzenspeicher.

Die FE-Rechnung mit PARDISO lieferte dagegen nicht den Referenzwert:

| | Gmsh 2 mm | fTetWild 2 mm |
|---|---:|---:|
| Tetraeder | 102.095 | 192.427 |
| Freiheitsgrade | 480.135 | 882.261 |
| Matrixeinträge | 37.407.181 | 69.092.492 |
| PARDISO | 38,17 s | 108,30 s |
| Spitzenspeicher | 9,18 GB | 18,83 GB |
| relativer Restfehler | 5,11e-09 | 1,70e-11 |
| Nachgiebigkeit | 8,137096 N*mm | **8,512958 N*mm (+4,62 %)** |
| Auslastung | 0,1710485 | **0,0545161 (-68,1 %)** |

Die vorgegebenen Abweichungskriterien sind nicht erfüllt. Eine Kontrolle der
Randbedingungen zeigt bei beiden dieselbe Gesamtkraft von -100 N in z, aber
unterschiedliche Knoten- und Lagerzahlen sowie unterschiedliche Punkte auf der
Oberfläche. Eine falsch eingelesene Gesamtlast ist damit ausgeschlossen; welches
Modell den wahren Spannungswerten näher liegt, ist nicht entschieden. Deshalb
wurde kein 1,5-mm-Lauf mehr gestartet und fTetWild wird nicht integriert.
`spikes/ftetwild_vergleich.py` bleibt als Reproduktionsmessung erhalten.

### Grob-zu-fein: reale Abnahme nicht bestanden (27.10.2026)

Der vorhandene Stufenbaustein wurde unverändert mit 3 mm/40 Iterationen,
1,5 mm/25 Iterationen und 1 mm bis zur Konvergenz gegen den vollen 1-mm-Lauf
gerechnet. Die 80 vorbereitenden Tests bestanden. Bei 1,5 mm stieg die
Nachgiebigkeit zwischenzeitlich auf rund 2.900 N*mm; bei 1 mm erholte sich der
Entwurf wieder. Die feine Stufe endete nach 47 Iterationen, insgesamt dauerte
der Lauf 11.418 s (3,18 h).

| Kriterium | Voller 1-mm-Lauf | Grob-zu-fein | Ergebnis |
|---|---:|---:|---|
| Nachgiebigkeit | 8,80485 N*mm | 8,513920 N*mm | **3,30 % statt höchstens 2 %** |
| Volumenabweichung | -- | 0,0051 % | bestanden |
| Festigkeitsabweichung | -- | 1,90 % | bestanden |
| Ort der höchsten Auslastung | -- | 13 mm entfernt | **nicht bestanden** |
| Führende Mode | `zug_eben` | `zug_eben` | bestanden |
| Gekippte Zellen | -- | **17,23 % statt höchstens 2 %** | **nicht bestanden** |
| Zulässigkeit | gegeben | gegeben | bestanden |

Die Endtopologie unterscheidet sich damit deutlich, und der Lauf ist langsamer
als der volle 1-mm-Lauf. Die aktuelle Stufenfolge wird **nicht produktiv
aktiviert**. Die Daten liegen in `ergebnisse/stufenlauf_1mm.npz`,
`ergebnisse/stufenlauf_verlauf.jsonl` und `ergebnisse/stufenlauf_abnahme.json`;
das Messskript ist `spikes/stufen_vergleich.py`.

### Diagnose und zweiter Stufenversuch (27.10.2026)

Die Zwischenstände wurden nun einzeln abgelegt. Trilineare statt diskreter
Dichteübertragung ändert den 1,5-mm-Sprung praktisch nicht
(2.903,05 gegen 2.903,14 N*mm). Beide Entwürfe bilden eine einzige
Materialkomponente, die mit dem Lager verbunden ist; freischwebende Inseln sind
also nicht die Ursache. Ein frischer 1,5-mm-Lauf kommt dagegen auf 25,76 N*mm,
der übertragene 3-mm-Entwurf auf 2.903 N*mm. Die 3-mm-Stufe erzeugt damit zu
schwache Lastpfade.

Der zweite Versuch entfiel die 3-mm-Stufe (1,5 mm/50, dann 1 mm). Beim Abbruch
zeigte sich außerdem ein Sprung von beta 8 auf 16 bei Iteration 100; die
folgenden Iterationen kosteten 1.870, 1.858 und 3.756 s. Der Lauf wurde deshalb
mit beta-Faktor wurzel(2) statt 2 wiederholt. Die extremen Lösezeiten verschwanden.

| | erster Versuch | beta mit wurzel(2) |
|---|---:|---:|
| Gesamtzeit | 11.418 s | 8.682 s |
| feine Iterationen | 47 | 100 (Iterationsgrenze) |
| Nachgiebigkeit | 8,513920 N*mm | 9,231012 N*mm |
| Abweichung in c | 3,30 % | **4,84 %** |
| Ort der höchsten Auslastung | 13 mm | 3 mm |
| gekippte Zellen | 17,23 % | **11,73 %** |
| Festigkeitsabweichung | 1,90 % | 2,77 % |
| Mode | gleich | gleich |

Der sanftere beta-Fahrplan verhindert die Löserkosten, behebt aber nicht die
Topologieabweichung. Auch die zweite Abnahme ist nicht bestanden: c über 2 %,
Ort über 2 Voxelkanten und mehr als 2 % gekippte Zellen. **Die Stufenfolge bleibt
deaktiviert.** Die Daten liegen in `ergebnisse/stufenlauf_beta_1mm.npz` und
`ergebnisse/stufenlauf_beta_abnahme.json`.

### PARDISO im Tetraeder-Nachweis integriert (27.10.2026)

`loese_tetraeder` und `nachweis_am_netz` akzeptieren jetzt `loeser`:
`automatisch` (PARDISO, wenn installiert, sonst SuperLU), `pardiso` und
`superlu`. Fehlt PARDISO bei erzwungener Auswahl, erscheint eine klare
Fehlermeldung. Ohne Paket bleibt der bisherige Ablauf unverändert. Die 42
gezielten Tests decken Gleichheit der Lösungen, automatische Auswahl, Rückfall
und Fehlermeldung ab.

Der reale 2-mm-Integrationslauf in einer isolierten Umgebung mit Projekt und
PARDISO liefert **c = 8,1371 N*mm und Auslastung 0,1710**, also dieselben Werte
wie der Bezug. Er dauert 286 s einschließlich Aufbau gegenüber rund 3.103 s mit
SuperLU. Damit ist PARDISO auch im tatsächlichen Nachweispfad validiert, nicht
nur im Matrixvergleich. Die Projektumgebung `so` wurde nicht verändert.

### Brücken-Rückwärtsweg: Mikrooptimierungen ohne Gewinn (27.10.2026)

Eine echte 1-mm-Iteration mit Festigkeit kostete im Profil 99,1 s, davon
9,35 s Kette rückwärts und 9,13 s Brücken-Rückwärtsweg. Einzelposten:
`_normierter_anteil` 2,98 s, `_brueckenkandidat` 1,88 s,
`_brueckenvorrat` 1,32 s.

Geprüft wurden: früher Ausstieg bei Nullkandidaten und bei komplett leerer
Normierung sowie einmal berechnete Exponenten `q(a,b)`. Alle 71 Brücken- und
Gradiententests bleiben bitgleich. Diese Änderungen bleiben im Code, bringen
aber am realen Bauteil keine nennenswerte Zeitersparnis.

Eine Bündelung aller Ankerpaare als Feldstapel wurde ebenfalls getestet. Sie
kostete 11,41 statt 9,27 s und wurde deshalb vollständig entfernt. Fazit: Der
verbleibende Engpass liegt in der Vielzahl der Feldoperationen, nicht in
Skalar-Logarithmen oder einfachen Nullfällen. Weitere Mikrooptimierungen mit
Messrauschen werden nicht verfolgt; für einen echten Gewinn braucht es eine
algorithmische statt einer kosmetischen Änderung.

**Auch ein Numba-Kernel für die Span-Streuung wurde verworfen.** Er bestand alle
71 Tests bitgleich, kostete aber zunächst durch Neukompilierung je Aufruf 211 s.
Nach dem einmaligen Zwischenspeichern des Dispatchers blieb die Messung bei
9,38 statt 9,27 s. Die vielen kleinen Aufrufe kosten damit mehr als die
kompilierte Streuung spart. Die Integration und die Datei wurden entfernt; die
Testumgebung bleibt optional und unverändert.

**Auch ein kompletter kompilierter Schichtkernel wurde gemessen und verworfen.**
Der Numba-Kernel übernahm alle Ankerpaare und Richtungen einer Schicht einschließlich
Normierung und Streuung. Alle 71 Brücken- und Gradiententests bestanden; zusätzlich
waren fünf kleine Zufallsfälle mit je drei Adjungierten und der reale 1-mm-Fall mit
drei Adjungierten bitgleich zur Python-Referenz. Beim realen Bauteil kostete die
Kette rückwärts mit Python 9,447 s, mit Numba im ersten Aufruf 12,119 s und warm
10,920 s. Numba war damit trotz Kompilierung um 15,6 % langsamer. Der Kernel und
seine Integration wurden vollständig entfernt. Die vielen großen temporären
NumPy-Felder bleiben auch im kompilierten Kernel erhalten; die reine Kompilierung
der äußeren Schleifen löst den Engpass nicht.

### MTOP mit 1-mm-Entwurf und 2-mm-FE: schnell, aber zu ungenau (29.10.2026)

Ein isolierter MTOP-Prototyp in `optimize/mtop.py` verbindet die unveraenderte
1-mm-Entwurfskette mit einem 2-mm-Voxel-FE-Modell. Die Dichten werden nach
physischem Ort volumengewichtet gemittelt; ausserhalb des feinen Gitters gilt
Dichte null. Die Gradienten laufen ueber die exakte Transponierte zurueck. Sieben
Tests bestehen, darunter Differenzenquotienten fuer Nachgiebigkeit, Festigkeit
und Volumen sowie verschobene und teilweise ausserhalb liegende Gitter.

Der Vergleich verwendet dieselbe reale 1-mm-Dichte auf beiden FE-Netzen, jeweils
mit Festigkeitsrechnung und den Loesereinstellungen des Optimierungslaufs:

| | volles 1-mm-FE | MTOP mit 2-mm-FE | Abweichung |
|---|---:|---:|---:|
| Zeit | 105,94 s | **10,58 s** | Faktor **10,01** |
| Nachgiebigkeit | 8,915959 N*mm | 9,373161 N*mm | **+5,13 %** |
| hoechste Auslastung | 0,098484 | 0,081072 | **-17,68 %** |
| maximale Verschiebung | 0,110287 mm | 0,118864 mm | +7,78 % |
| relative Gradientennorm | -- | -- | **57,94 %** |

Die grobe FE-Rechnung unterschaetzt insbesondere die hoechste Auslastung deutlich.
Damit ist die zuvor festgelegte Genauigkeitsabnahme nicht bestanden. Ein
vollstaendiger MTOP-Optimierungslauf wurde deshalb nicht gestartet und MTOP wird
nicht produktiv integriert. Das Messskript `spikes/mtop_vergleich.py` und die Daten
in `ergebnisse/mtop_zustand_2mm.json` bleiben als Reproduktionsnachweis erhalten.

### Feste Iterationsgrenze statt Konvergenzabbruch (29.10.2026)

Auf Entscheidung des Nutzers ist der automatische Abbruch ueber
`aenderung_rms` und `grauanteil` entfernt. Jeder neue Optimierungslauf rechnet
bis `max_iterationen` (Vorgabe 150) und meldet `iterationsgrenze`. Ein manuell
verworfener Lauf wird nach einer Aenderung ohnehin neu gerechnet; technische
Fehlerabbrueche und der manuelle Abbruch bleiben unveraendert.

Die beiden Groessen bleiben als Diagnose im Protokoll. `pruefe_konvergenz` warnt
weiter, wenn die Nachgiebigkeit am Ende noch pendelt, und die Zulaessigkeit von
Volumen und Festigkeit wird weiter gesondert geprueft. Alte Ergebnisse mit dem
Abbruchgrund `konvergiert` koennen weiter ausgewertet werden. Die oeffentlichen
Schwellen, `darf_abbrechen`, `ABBRUCH_FENSTER` und ihre Oberflaechentexte sind
entfernt. Die gezielten 207 Tests der betroffenen Ablaeufe bestehen.

### AMG-Hierarchie am aktuellen Stand bestaetigt, mit Stressfall (29.10.2026)

Der direkte Vergleich lief ueber vier echte 1-mm-Optimierungsiterationen mit
Festigkeitsbedingung, identischem Start, Warmstart und Suchtoleranz. Die Gesamtzeit
enthaelt zusaetzlich den Aufbau der Funktionale und die Schlussauswertung.

| | jede Hierarchie neu | gehalten (`HOECHSTALTER=5`) |
|---|---:|---:|
| Gesamtzeit | 343,95 s | **305,76 s** |
| Iteration 1 | 73,41 s | 74,07 s |
| Iteration 2 | 63,47 s | **46,25 s** |
| Iteration 3 | 62,01 s | 61,75 s |
| Iteration 4 | 62,78 s | **40,89 s** |
| Nachgiebigkeit | 8,993878297 N*mm | 8,993878352 N*mm |
| hoechste Auslastung | 0,049844402 | 0,049844430 |

Das ist **Faktor 1,125**. Die relative Nachgiebigkeitsdifferenz betraegt 6,1e-9,
die maximale Dichtedifferenz 6,2e-7. Die bisherigen Einstellungen
`HOECHSTALTER=5` und `KRYLOV_ANSTIEG=1,3` bleiben deshalb unveraendert. Die Daten
stehen in `ergebnisse/amg_lauf_vergleich.json`, das Skript ist
`spikes/amg_lauf_vergleich.py`.

Ein zusaetzlicher Stresstest mit sechs kuenstlich um hoechstens zwei Prozent
geglättet gestoerten Dichtefeldern zeigt das Restrisiko. Die erste gehaltene
Hierarchie brauchte bei der zweiten Matrix **510 statt 25 Krylov-Iterationen und
481,44 statt 25,13 s**; erst danach erfolgte der automatische Neuaufbau. Der Lauf
wurde nach 1.200 s abgebrochen und ist keine vollstaendige Vergleichsmessung. Er
belegt, dass eine veraltete Hierarchie ausserhalb des realen Optimierungspfads
extrem langsam werden kann. Eine Parameteraenderung wird davon nicht abgeleitet;
sie muesste an einem entsprechenden realen Fall geprueft werden.

### Spannungsreferenz: P1-Vorkonditionierung verworfen (29.10.2026)

Fuer die offene Spannungskonvergenz bei 3, 2 und 1,5 mm waere ein feineres Netz
noetig. Ein gleichmaessiges 1,25-mm-P2-Modell ist mit 24 GB RAM nicht belastbar
geplant: Bereits 1,5 mm benoetigte mit PARDISO 20,40 GB. Deshalb wurde die offene
P1-Vorkonditionierung fuer das P2-System isoliert geprueft.

Der erste Selbsttest deckte zwei Umsetzungsfehler auf: x-, y- und z-Freiheitsgrade
am selben Punkt muessen richtungsweise zugeordnet werden, und die grobe P1-Wirkung
braucht eine feine Glättung. Mit direkter P1-Zerlegung und Jacobi-Glättung besteht
der Wuerfeltest: 97 Krylov-Iterationen, Rest 9,32e-09 und c-Differenz 2,86e-11.

Am realen 2-mm-Netz (102.089 Tetraeder, 484.635 freie P2-Freiheitsgrade) versagt
derselbe Ansatz dagegen: Nach 2.000 Krylov-Iterationen und 232,16 s betraegt das
relative Residuum **19,7648**. Die Loesung ist unbrauchbar und wird nicht bewertet.
Die Daten liegen in `ergebnisse/nachweis_2mm_p1/p1.json`, der Versuch in
`spikes/p1_vorkonditionierer.py`. Er wird nicht produktiv integriert.

Damit bleibt die Spannungskonvergenz weiterhin offen: 3 mm liefert 0,1104, 2 mm
0,1710 und 1,5 mm 0,1424. Eine feinere Referenz wurde nicht erreicht; diese Grenze
muss in jedem spaeteren Festigkeitsvergleich mitgenannt werden.

### Screening auf Kragarm und Bruecke (29.10.2026)

Zwei zusaetzliche 3D-Bauteiltypen liefen mit 3 mm, Festigkeitsbedingung und den
neuen festen 150 Iterationen ohne Warnungen. Der Kragarm erreicht c = 9,637300
N*mm und G = 0,062766, die Bruecke c = 0,951118 N*mm und G = 0,012057. Mit
gehaltener AMG-Hierarchie dauern sie 52,31 s und 38,06 s. Die frischen Gegenlaeufe
brauchen 67,98 s und 62,10 s; der Gewinn ist damit Faktor 1,300 beziehungsweise
1,631. Nach 150 Iterationen unterscheiden sich 22 von 3.744 Zellen am Kragarm
(0,588 %) und 12 an der Bruecke (0,321 %) binaer, jeweils unter der 2-%-Grenze.
Die kompletten Werte und die Einordnung aller bisherigen Verfahren stehen in
`docs/vergleich.md`. Die Messskripte und Daten liegen in
`spikes/screening_bauteiltypen.py` und `ergebnisse/screening_*`.

### Voller 1-mm-Vergleich: Hierarchiehalten verliert und wird Standard aus (29.10.2026)

Beide Varianten rechneten 150 Iterationen mit Festigkeitsbedingung. Die gehaltene
Variante erreichte beim ersten Prozess das 8-Stunden-Limit bei Iteration 144 und
wurde ab Checkpoint 140 fortgesetzt. Alle 150 Iterationen liegen fuer beide vor.

| | frische Hierarchie | gehalten |
|---|---:|---:|
| Gesamtzeit | **12.505,27 s (3,47 h)** | 16.826,72 s (4,67 h) |
| Nachgiebigkeit | 8,793973 N*mm | 8,793169 N*mm |
| hoechste Auslastung im Optimierungsmodell | 0,047455 | 0,047443 |
| Volumenanteil | 0,499984 | 0,499976 |
| Grauanteil | 0,036629 | 0,037564 |
| binaer andere Zellen | 1.500 von 318.087 (0,472 %) | -- |

Die gehaltene Hierarchie ist damit **34,56 % langsamer**. Die Dichten unterscheiden
sich im Maximum um 1,0021, im Mittel um 0,00507; 3.900 Zellen weichen um mehr als
0,1 ab. Die geringe Abweichung der Nachgiebigkeit allein reicht deshalb nicht als
Gleichwertigkeitsnachweis.

Fuer die unabhaengige Gegenprobe wurden beide STL-Modelle mit VTK auf 2 mm
vergroebert und erfolgreich auf Wasserdichtheit geprueft (Volumenaenderung hoechstens
0,0224 %). PARDISO liefert:

| Endmodell | Nachgiebigkeit | Auslastung | Tetraeder | Nachweiszeit |
|---|---:|---:|---:|---:|
| frisch | 8,3167 N*mm | **0,09777** | 104.777 | 220,2 s |
| gehalten | 8,2777 N*mm | **0,21320** | 103.355 | 219,2 s |

Die gehaltene Variante ist damit nicht nur langsamer; ihr Endmodell weist im
unabhaengigen Nachweis eine mehr als doppelt so hohe Auslastung auf. Deshalb ist
`hierarchie_halten` jetzt standardmaessig **False**. Die Option bleibt fuer kleinere
Modelle ausdruecklich aktivierbar, wo die Screening-Laeufe schneller waren. Die
Spannungskonvergenz des Nachweises bleibt davon getrennt weiterhin offen. Die Daten
stehen in `ergebnisse/amg_lauf_vergleich_150_komplett.json`.

### Lokale Spannungsreferenz: Background Field korrigiert, Qualitaet ungenuegend (29.10.2026)

Fuer die frische 1-mm-Endgeometrie wurde die gleichmaessige 2-mm-P2-Loesung als
Verfeinerungsindikator verwendet. Der erste Versuch ergab exakt dasselbe Netz: Der
Gmsh-Adapter las das Größenfeld ein, aktivierte es aber nicht ausdruecklich und liess
die Größenvererbung von der Oberflaeche zu. `vernetze_tetraeder_adaptiv` bindet jetzt
`PostView` als `Background Field` und setzt `MeshSizeExtendFromBoundary = 0`. Alle 19
Gmsh-Adaptertests bestehen.

Die reale lokale Verfeinerung auf 1,5 bis 2,0 mm wurde danach erneut gerechnet:

| | gleichmaessig 2 mm | lokal 1,5–2,0 mm |
|---|---:|---:|
| Tetraeder | 104.777 | 104.384 |
| Nachgiebigkeit | 8,316698 N*mm | 8,403216 N*mm (**+1,04 %**) |
| Auslastung | 0,0977748 | 0,0960284 (-1,79 %) |
| minimale Elementgüte | -- | **0,000008** |
| Elementgüte Median | -- | 0,537879 |
| laengste Kante | -- | **93,7777 mm** |

Die vorab festgelegten Grenzen (Güte mindestens 0,01, Median mindestens 0,3, Kante
hoechstens 3 mm) sind nicht erfuellt. Die lokale Rechnung wird deshalb nicht als
Spannungsreferenz freigegeben. Die Daten liegen in
`ergebnisse/nachweis_lokal_1.5_2.json`. Eine bessere Referenz braucht eine
Oberflaechenvernetzung mit kontrollierter Qualitaet, nicht nur weitere FE-Loeser.

### AMG-Parameterstudie: BSR-Energie zu wenig Gewinn (29.10.2026)

Auf zwei realen 1-mm-Matrizen wurden Standard-AMG, 3x3-BSR, BSR mit
Energie-Glättung und Root-Node verglichen. BSR-Energie war im isolierten Vergleich
rund 25 % schneller und brauchte deutlich weniger Krylov-Iterationen. Root-Node war
mit 600 beziehungsweise 380 Iterationen deutlich langsamer und wurde verworfen.

Der entscheidende Lauf mit vier echten Optimierungsiterationen und Festigkeit zeigte
jedoch nur **4,85 % Gewinn** (325,15 gegen 310,10 s). Die Nachgiebigkeit unterschied
sich um 1,62e-7 relativ, die maximale Dichtedifferenz betrug 1,33e-5. Da der Gewinn
unter der vorher festgelegten 20-%-Schwelle liegt, erfolgt weder ein Langlauf noch
eine produktive Integration. Die Daten stehen in `ergebnisse/amg_parameter.json`
und `ergebnisse/amg_bsr_lauf.json`.

### Hybrides MTOP: 1,91x schneller, aber 24 % andere Topologie (29.10.2026)

Der Hybridlauf rechnete 100 Iterationen mit 1-mm-Entwurf und 2-mm-FE, danach 50
Iterationen vollstaendig mit 1-mm-FE. Der kurze Uebergangstest bestand vorher ohne
Warnungen. Die Grobstufe dauerte 2.225,17 s, die Feinstufe 4.318,36 s, zusammen
**6.543,53 s (1,82 h)** statt 12.505,27 s beim frischen Referenzlauf -- Faktor 1,91.

Die Abnahme gegen den Referenzlauf ist trotzdem eindeutig nicht bestanden:

| Kriterium | Hybrides Ergebnis |
|---|---:|
| Nachgiebigkeit | 8,577406 N*mm (**-2,46 %**) |
| hoechste Auslastung im Optimierungsmodell | 0,049713 (**+4,76 %**) |
| binaer andere Zellen | **76.374 von 318.087 (24,01 %**) |
| Volumenanteil | 0,499896 |
| Grauanteil | 0,034933 |

Damit wird auch diese Kombination nicht produktiv aktiviert. Ein unabhaengiger
Tetraedernachweis wurde wegen der grossen Topologieabweichung nicht mehr gestartet.
Die Daten liegen in `ergebnisse/hybrid_100_50.json` und
`ergebnisse/hybrid_100_50_vergleich.json`.

### Netgen und fTetWild: keine validierte Gmsh-Alternative (29.10.2026)

Fuer die Spannungsreferenz und die Gmsh-Lizenzfrage wurden zwei Alternativen in
isolierten Umgebungen geprueft. Netgen 6.2.2608 funktioniert am Wuerfel, bricht an
der realen 2-mm-Haut aber mit degenerierten Dreiecken und Topologiefehlern ab; auch
geaenderte Kantenparameter halfen nicht. Es gibt kein verwertbares Netz.

fTetWild erzeugt dagegen ein sehr gutes Netz: 189.360 Tetraeder, minimale Güte
0,220, Median 0,744, keine degenerierten Elemente und Volumenabweichung +0,031 %.
Die mechanische Auswertung mit identischen ortsbezogenen Randbedingungen und
PARDISO zeigt trotzdem keine ausreichende Uebereinstimmung:

| | Gmsh 2 mm | fTetWild 2 mm | Abweichung |
|---|---:|---:|---:|
| Nachgiebigkeit | 8,316698 N*mm | 8,544456 N*mm | **+2,74 %** |
| Auslastung | 0,0977748 | 0,0546055 | **-44,16 %** |
| PARDISO-Loesezeit | 27,9 s | 113,8 s | -- |
| Spitzenspeicher | -- | 17,58 GB | -- |

Damit bleibt fTetWild ebenfalls ausgeschlossen. Die Spannungskonvergenz ist weiterhin
offen. Fuer eine kommerzielle Auslieferung gibt es derzeit keinen validierten
Gmsh-Ersatz; die realistischen Optionen sind eine kommerzielle Gmsh-Lizenz, eine
andere Produktlizenz oder ein neuer Vernetzungsversuch mit bestandener FE-Abnahme.

### pythonocc ist als STEP-Leser validiert und integriert (29.10.2026)

`validation/occ_step.py` liest STEP mit pythonocc und vernetzt jede CAD-Flaeche
einzeln, sodass `flaechennummer` erhalten bleibt. Die Paketgruppe `occ` aktiviert
den Import; ohne pythonocc bleibt Gmsh der Rückfall. Das genaue Volumen stimmt mit
Gmsh ueberein (275.850,38762664254 mm^3), die Bounding Box misst 150 x 25 x 75 mm,
und die neun analytischen Flächen werden gefunden. Die vernetzte Haut ist
wasserdicht. Entscheidend: Gitter, aktive/feste/leere Zellen, Lager-DOFs und
Kraftvektoren sind im echten Aufbau exakt identisch. Damit ist der STEP-Teil
validiert; die 44 Tests der OCC- und Geometriefaelle bestehen.

### fTetWild: Orientierung ist nicht die Ursache (29.10.2026)

Alle 189.360 fTetWild-Tetraeder hatten negative Orientierung, alle Gmsh-Tetraeder
positive. Nach dem Umdrehen bleiben Nachgiebigkeit (8,5444560847) und Auslastung
(0,0546054940) praktisch unveraendert. Die Abweichung kommt also aus dem anderen
Netz und seiner Spannungsverteilung, nicht aus der Knotenreihenfolge. Die Wahl
faellt damit nicht zugunsten fTetWilds aus. Die rohe Maximalauslastung betraegt
0,05542 gegen 0,17917 bei Gmsh; bereits vor der Glaettung liegen die Netze weit
auseinander. Fuer eine Gleichwertigkeitsaussage fehlt weiterhin eine abgesicherte
Spannungsreferenz.

### Drei-Wege-Nachweis derselben 2-mm-Haut (29.10.2026)

| | Gmsh | fTetWild | Netgen |
|---|---:|---:|---:|
| Nachgiebigkeit | 8,316698 N*mm | 8,544456 N*mm (+2,74 %) | kein Netz |
| Auslastung | 0,0977748 | 0,0546055 (-44,16 %) | kein Netz |
| Tetraeder | 104.777 | 189.360 | -- |
| Loesezeit mit PARDISO | 39,20 s | 131,49 s | -- |
| Gesamtzeit des Nachweises | 238,6 s | 618,0 s inklusive Datenaufbau | nach 600 s abgebrochen |

Die fTetWild-Netzqualitaet ist sehr gut (Minimum 0,220, Median 0,744), aber die
mechanischen Werte sind nicht gleichwertig. Netgen bricht erneut mit degenerierten
Dreiecken und Topologiefehlern ab. Damit bleibt Gmsh die einzige abgeschlossene
Referenz; keine der beiden Alternativen wird produktiv integriert.

### Netgen: STL scheitert, direkter STEP-Import funktioniert (29.10.2026)

Netgens `STLGeometry` bricht an der realen Haut mit degenerierten Dreiecken und
Topologiefehlern ab, auch nach ASCII-Export und verschiedenen Parametern. Die Haut
ist dennoch wasserdicht, ohne degenerierte Dreiecke und mit plausiblen Volumina.
Der direkte Weg ueber `OCCGeometry` aus derselben Original-STEP funktioniert dagegen.
Damit liegt die Ursache im STL-/Oberflaechenweg, nicht an einem grundsätzlichen
Netgen-Versagen.

Fuer die Originalgeometrie ergibt Netgen 166.215 Tetraeder, minimale Güte 0,344,
Median 0,750 und keine degenerierten Elemente. Die Gmsh-Referenz auf 2 mm enthaelt
162.130 Tetraeder. Mit denselben ortsbezogenen Randbedingungen und PARDISO:

| Originalmodell | Gmsh | Netgen | Abweichung |
|---|---:|---:|---:|
| Nachgiebigkeit | 5,424579 N*mm | 5,454332 N*mm | **+0,55 %** |
| Auslastung | 0,0469908 | 0,0460420 | **-2,02 %** |

Der direkte Netgen-STEP-Import ist damit technisch brauchbar. Fuer den Nachweis der
exportierten STL-Endmodelle loest er das Problem nicht, da gerade dieser STL-Weg
scheitert. Eine Integration haengt deshalb von einem zuverlaessigen STEP- oder
Oberflaechenexport ab.

### Mehrkern fuer den Loeser: gemessen, kein grosser Hebel (31.10.2026)

Anlass: pyamg rechnet seriell, und der Loeser macht den Hauptteil der
Iteration aus. Gemessen am 1-mm-Bauteil (Ryzen 5 3600, 6 Kerne / 12 Threads):

| Messung | Ergebnis |
|---|---|
| CPU-Zeit / Wanduhrzeit einer Iteration (`kernauslastung.py`) | **1,01** (89 s Wand, 90 s CPU): ein Thread von zwölf |
| Matrix-Vektor-Produkt, 1.009.008 DOF, 78,8 Mio. Nichtnullen (`spmv_threads.py`) | seriell 83 ms; 2 Threads 1,76x, 4 Threads 1,95x, 6 und 12 Threads 1,89x |
| float32-Hierarchie als Vorkonditionierer, float64-CG (`amg_float32.py`) | Aufbau 27,7 statt 24,4 s, Loesen 47,0 statt 57,2 s (-18 %), gleiche 52 Zyklen, gleiches c (8,915958715) |

**Folgerung:** scipy gibt die GIL frei, aber das Produkt ist bandbreitenbegrenzt
und skaliert nur bis rund 1,9x. Der Gauss-Seidel-Glaetter ist seriell, der
Hierarchieaufbau (22 bis 28 s) ebenfalls. Ein Mehrkernweg kann den Loeser also
auch im Idealfall nur grob halbieren. float32 bringt gesamt rund 8 %
(74,7 statt 81,6 s je Aufbau plus Loesen).

**AMGCL (MIT, OpenMP, 3x3-Block) ist auf diesem Rechner nicht erreichbar:**
kein PyPI-Paket (`pip` findet keine Fassung), Eigenbau braucht einen
C++-Compiler (nicht installiert), und Smart App Control blockiert selbst
gebaute Binaerdateien (siehe `umgebung.md`). Die 50 % aus der Veroeffentlichung
(Demidov 2022) sind auf diesem Speicher ohnehin nicht zu erwarten.

**Noch nicht gemessen:** float32 in der Optimierungsschleife (Verhalten bei
gehaltener Hierarchie, Auswirkung auf die Iterationszahl ueber den ganzen Lauf);
CLAUDE.md verlangt float64, ein float32-Vorkonditionierer beruehrt das und
braeuchte einen begruendeten Konzeptvorschlag.

### Spannungskonvergenz des Nachweises: die Auswertevorschrift ist die Ursache, nicht das Netz (31.10.2026)

Vor einem Bau der Finite-Cell-Methode wurde gemessen, woher die uneinheitliche
Auslastung kommt (`spikes/spannung_konvergenz.py`, Entwurf A, PARDISO, Netze mit
Kante 3 / 2 / 1,5 mm; 32.037 / 102.095 / 233.195 Tetraeder). Je Netz wurden
Glaettungsradius (0, 1, 2 mm) und Ausschlusszone (3, 6, 9 mm) variiert.

| Auswertung | 3 mm | 2 mm | 1,5 mm |
|---|---:|---:|---:|
| roh, kein Glaetten, Zone 3 mm | 0,154 | 0,326 | **0,668** |
| Vorschrift heute (Radius 1 mm, Zone 3 mm) | 0,110 | 0,171 | 0,142 |
| Radius 1 mm, Zone 6 mm | 0,082 | 0,087 | 0,142 |
| Radius 1 mm, Zone 9 mm | 0,082 | 0,087 | 0,053 |
| Radius 2 mm, Zone 6 mm | 0,055 | 0,049 | 0,057 |
| p99 (Radius 1 mm, Zone 3 mm) | 0,0317 | 0,0331 | 0,0326 |
| p99,9 (Radius 1 mm, Zone 3 mm) | 0,0523 | 0,0446 | 0,0435 |

**Befunde (gemessen):**
1. Die Spitze der heutigen Vorschrift sitzt 5 bis 9 mm von der Lager-/Lastzone,
   also direkt hinter der Ausschlusszone (3 mm). Vergroessert man die Zone auf
   6 mm, faellt der Wert und die Spitze wandert 25 bis 28 mm weg.
2. Der rohe Maximalwert **waechst mit der Netzfeinheit** (0,154 / 0,326 / 0,668)
   und sitzt bei allen drei Netzen am selben Ort (ca. x 16 bis 18, y 25, z 18 bis
   20, an der oberen Flaeche): das ist eine **Spannungssingularitaet** der
   Geometrie, kein Diskretisierungsfehler eines glatten Feldes. Ein Element
   hoeherer Ordnung (FCM) wuerde den Wert dort eher noch steigern.
3. Die Verteilung selbst ist konvergiert: p99 und p99,9 bleiben bei 3 bis 5
   Prozent zusammen.
4. Mit einem Glaettungsradius von 2 mm und Zone 6 mm liegen die drei Netze bei
   0,055 / 0,049 / 0,057 und die Spitze am selben Ort (14 / 24 / 7 mm).

**Folgerung:** FCM wird **nicht** gebaut. Die offene Frage ist die
Auswertevorschrift des Konzepts, deren Radius (Voxelkante) und Zone (zwei
Lagen) an die Aufloesung gebunden sind. Damit aendert sich die Bedeutung der
Festigkeitsbedingung mit der Voxelgroesse. **Konzeptvorschlag (nicht
umgesetzt):** Radius und Zone als physikalische Laengen in mm angeben, nicht
als Vielfache der Voxelkante; ihren Wert mit Druckversuchen eichen (offener
Punkt "Auswertevorschrift fuer lokale Spannungen"). Eine Aenderung am Konzept
braucht Freigabe.

**Grenzen:** ein Bauteil, ein Lastfall, ein Entwurf; die Zahlen des
2-mm-Netzes mit Radius 1 mm / Zone 3 mm (0,1710) stimmen mit dem fruehen
Nachweis ueberein. Ob 2 mm der richtige physikalische Radius ist, ist eine
Annahme, keine Messung.

### Netzvergleich mit der Regelfamilie: fTetWild ist nicht widerlegt, aber nicht gleichwertig (31.10.2026)

Anlass: fTetWild wurde verworfen, weil die geglättete Höchstauslastung 44 % unter der
von Gmsh lag. Der Befund "Spannungskonvergenz" (oben) hat gezeigt, dass diese Größe
an einer Singularität und an Radius und Zone der Vorschrift hängt. Beide Netze der
2-mm-Haut gingen deshalb durch dieselben Vorschriften (`spikes/netz_spannungsvergleich.py`,
PARDISO, dieselben ortsbezogenen Randbedingungen). Entwurf "frisch" ist der 150er-Lauf aus
dem Hierarchie-Vergleich, Entwurf A der 1-mm-Bezugslauf.

| Auswertung | frisch: Gmsh | fTetWild | Abw. | A: Gmsh | fTetWild | Abw. |
|---|---:|---:|---:|---:|---:|---:|
| Nachgiebigkeit c | 8,3167 | 8,5445 | +2,74 % | 8,1371 | 8,5073 | +4,55 % |
| roh, Zone 3 mm | 0,1792 | 0,0554 | −69,1 % | 0,3261 | 0,0527 | −83,8 % |
| Radius 1 mm, Zone 3 mm (bisheriges Kriterium) | 0,0978 | 0,0546 | −44,2 % | 0,1710 | 0,0539 | −68,5 % |
| Radius 1 mm, Zone 6 mm | 0,0766 | 0,0398 | −48,0 % | 0,0865 | 0,0398 | −54,0 % |
| Radius 2 mm, Zone 3 mm | 0,0563 | 0,0533 | −5,3 % | 0,0533 | 0,0517 | −3,0 % |
| Radius 2 mm, Zone 6 mm | 0,0401 | 0,0394 | −1,8 % | 0,0485 | 0,0396 | −18,4 % |
| p99 (Radius 2 mm, Zone 6 mm) | 0,02933 | 0,03011 | +2,6 % | 0,02956 | 0,02993 | +1,3 % |
| p99,9 (Radius 2 mm, Zone 6 mm) | 0,03556 | 0,03595 | +1,1 % | 0,03575 | 0,03571 | −0,1 % |

Gemessen:

- Der Abstand zwischen den Netzen hängt von der Vorschrift ab, er reicht von −1,8 % bis
  −84 %. Mit einer Spitzengröße allein lässt sich fTetWild weder verwerfen noch freigeben.
- Die Masse der Spannungsverteilung stimmt überein: p99 und p99,9 weichen höchstens
  2,6 % ab, bei beiden Entwürfen.
- fTetWild zeigt keine Spitze über 0,054, Gmsh roh 0,18 bis 0,33. Bei Entwurf A liegen
  die Höchstwerte bei Radius 2 mm / Zone 6 mm an verschiedenen Orten
  (Gmsh (14,2; 24,0; 7,5), fTetWild (18,4; 10,8; 61,5)). **Auf der unsicheren Seite
  läge fTetWild, wenn die Gmsh-Spitzen echt sind.** Das ist nicht entschieden.
- Die Nachgiebigkeit liegt mit fTetWild um 2,7 bis 4,6 % höher, bei 1,8-fach mehr
  Tetraedern. Zum Vergleich: Gmsh selbst ändert sich zwischen 3, 2 und 1,5 mm um 2,0 und
  1,0 % (andere Haut). Eine Erklärung fehlt.

Später geprüft und nicht bestätigt (siehe Abschnitt am Ende): Die Randbedingungen hängen am Netz (gesperrte Freiheitsgrade
am Lager: 10.641 bei fTetWild, 4.233 bei Gmsh), und die ε-Hülle von fTetWild (Voreinstellung
1/1000 der Diagonale) lässt die Oberfläche am Lager nicht exakt eben. Das könnte die
Weichheit erklären. Ein Quader mit bekannter Lösung, mit beiden Verfahren vernetzt und mit
denselben Randbedingungen, würde die Frage trennen.

**Folgerung:** Der Verwerfungsgrund "−44 %" trägt nicht. fTetWild (MPL-2.0) ist damit
**weder als Gmsh-Ersatz freigegeben noch endgültig ausgeschlossen**. Zwei Dinge fehlen:
die Ursache der um 3 bis 5 % höheren Nachgiebigkeit und eine Aussage, welche der beiden
Spitzen echt ist. Kosten: 618 s gegen 239 s gesamt, 17,6 GB Spitzenspeicher
(bei 24 GB Rechner-RAM an der Grenze).

Einschränkung: Radius 2 mm / Zone 6 mm habe ich nach der Gmsh-Konvergenzstudie an Entwurf A
gewählt. Entwurf "frisch" und die fTetWild-Netze sind insofern außerhalb der Stichprobe,
Entwurf A selbst nicht. Ein physikalischer Wert für den Radius fehlt weiter.

### Gehaltene gegen frische Hierarchie: der Qualitätsteil der Begründung ist schwächer als vermerkt (31.10.2026)

Die Entscheidung `hierarchie_halten = False` stützte sich auf zwei Dinge: 34,56 % längere
Laufzeit und eine "deutlich andere" Auslastung des Endmodells (0,0978 gegen 0,2132). Die
zweite Zahl entsteht mit Radius 1 mm / Zone 3 mm. Dieselben beiden Endmodelle, 2 mm Gmsh:

| Auswertung | frisch | gehalten | Abw. |
|---|---:|---:|---:|
| Nachgiebigkeit c | 8,3167 | 8,2777 | −0,5 % |
| Radius 1 mm, Zone 3 mm | 0,0978 | 0,2132 | +118 % |
| Radius 1 mm, Zone 6 mm | 0,0766 | 0,2132 | +178 % |
| Radius 2 mm, Zone 3 mm | 0,0563 | 0,0606 | +7,7 % |
| Radius 2 mm, Zone 6 mm | 0,0401 | 0,0460 | +14,8 % |
| p99 (Radius 2 mm, Zone 6 mm) | 0,02933 | 0,02942 | +0,3 % |
| p99,9 (Radius 2 mm, Zone 6 mm) | 0,03556 | 0,03648 | +2,6 % |

Das gehaltene Endmodell hat eine örtliche Spitze (19,4; 25,0; 58,3) an der Oberseite, die
mit Radius 1 mm und Zone 6 mm bleibt (0,2132) und bei 2 mm Radius verschwindet. Sie ist
also eng, aber kein Rechenrauschen. Gemittelt über 2 mm ist der Unterschied 8 bis 15 %,
die Verteilung selbst ist gleich (p99 +0,3 %).

**Die Entscheidung bleibt**, aber allein wegen der Laufzeit (12.505 s gegen 16.827 s im
vollen 1-mm-Lauf). Der Satz "nicht gleichwertig" ist als Aussage über eine enge Spitze
zu lesen, nicht über das ganze Modell. Ob diese Spitze beim Druck zählt, zeigt nur ein Versuch.

### Durchsicht nach den Kimi-Meilensteinen und den Messungen dieser Sitzung (31.10.2026)

**1. Analyse.**

*Gemessen:* Hierarchie frisch gegen gehalten im 150er-Lauf bei 1 mm; Nachweis mit PARDISO
(286 s gegen rund 3.103 s); AMG auf P2-Tetraedern, P1-Vorkonditionierung und CHOLMOD als
verworfene Löser; MTOP und Hybrid-FE als verworfene Verfahren; Singularität und Regelabhängigkeit
der Nachweis-Auslastung; fTetWild und Gmsh unter der Regelfamilie (oben).

*Angenommen und offen:*

- Radius 2 mm und Zone 6 mm sind kein physikalischer Wert. Sie sind der Satz aus den erprobten Stufen (Radius 0, 1, 2 mm; Zone 3, 6, 9 mm), bei
  dem Gmsh-Netze von 3 bis 1,5 mm übereinstimmen (0,055 / 0,049 / 0,057).
- Alles Gemessene stammt von einem Bauteil und einem Lastfall.
- MKL/PARDISO: Intels Lizenz (ISSL) erlaubt die Weitergabe gebührenfrei; für PARDISO
  im Besonderen gibt es nur ältere, uneinheitliche Forenantworten. Den aktuellen
  Lizenztext der ausgelieferten Version vor einer Auslieferung lesen.
- Die Ursache der höheren Nachgiebigkeit mit fTetWild ist offen; die Vermutung (Randbedingungen,
  ε-Hülle) ist widerlegt, siehe "Warum rechnet fTetWild weicher als Gmsh?" am Ende.

*Frühere Befunde, die nicht mehr unbesehen gelten:*

- fTetWild "verworfen (−44 % Auslastung)": Der Grund trägt nicht (siehe oben).
- "Gehaltenes Endmodell nicht gleichwertig": Nur für die enge Spitze (siehe oben).
- Unberührt bleiben MTOP (c +5,13 %, Gradientennorm +57,94 %), Hybrid-FE (c −2,46 %,
  24,01 % andere Zellen) und die adaptiven Gmsh-Netze (Elementgüte 0,000008): Ihre Urteile
  stehen auf Gründen, die nicht von der Auswertevorschrift abhängen.

*Gegenüber dem Konzept:* Der Konvergenzabbruch ist auf Entscheidung des Nutzers entfernt
(29.10.2026). `docs/konzept.md` beschreibt ihn noch in den Zeilen 168, 183, 273 und 678.
Das Konzept ist verbindlich und nicht von mir zu ändern. **Vorschlag:** diese vier Stellen
auf "feste Iterationsgrenze; Änderung der Entwurfsvariablen und Grauanteil nur als
Diagnosegrößen im Protokoll" ändern, sobald es freigegeben ist.

**2. Aufräumen.** Erledigt: Z88-Protokolle und `downloads/` aus der Versionierung; drei
doppelte PARDISO-Zweige in `loese_tetraeder` zu einem; veraltete OCC-Aufrufe
(`brepgprop_VolumeProperties`, `brepbndlib_Add`) ersetzt; eine Endlosschleife in
`occ_step.py` (siehe 4). Nicht erledigt, zur Entscheidung:

- **Erledigt, auf Freigabe des Nutzers:** `optimize/mtop.py` und `validation/adaptive_netz.py`
  samt `vernetze_tetraeder_adaptiv` (aus `validation/gmsh.py`) liegen jetzt als
  `spikes/mtop.py` und `spikes/adaptive_netz.py`. Beide Verfahren sind nicht freigegeben und
  wurden nur von Tests und Messskripten benutzt. Die Tests bleiben in `tests/` (`conftest.py`
  legt `spikes/` auf den Suchpfad) und importieren jetzt `from mtop import ...` und
  `from adaptive_netz import ...`. Frühere Abschnitte nennen noch die alten Pfade.
- `fem/tetoperator.py` importiert private Namen aus `validation/tetraeder_fe.py`
  (`_VOIGT`, `_SCHUB_AB`): die Schichten laufen umgekehrt.
- Die Option `trilinear` im Gitterwechsel gehört zu "Grob-zu-fein", das deaktiviert ist.
- 19 Spikes sind neu hinzugekommen; mehrere haben ihre Frage beantwortet.

**3. Optimierung.** Keine. Es gab keine neue gemessene Engstelle, und ohne Vorher-Nachher-Zahl
ändere ich nichts. Gemessen vorhanden: volle Testsuite 489,75 s (2331 Tests); Nachweis bei
1 mm: Löser rund 2.800 von 3.103 s (SuperLU) beziehungsweise 286 s gesamt (PARDISO).

**4. Richtigkeit.**

- `python -m pytest`: 2331 bestanden, 1 übersprungen (`test_occ_step.py`, weil pythonocc in
  der Hauptumgebung fehlt). In der OCC-Umgebung laufen dessen drei Tests, ebenso
  `test_pardiso_nachweis.py` und `test_gmsh_adapter.py` (28 bestanden). `ruff check` und
  `ruff format --check` sauber.
- **Fehler gefunden und behoben:** In `lies_occ_step` sprang eine Fläche ohne Dreiecke per
  `continue` vor `explorer.Next()` aus dem Rumpf. Die Schleife hätte sich endlos auf dieser
  Fläche gedreht. Der Test dazu schlug vorher fehl.
- **Befund zur OCC-Haut, am selben Tag berichtigt:** Ich hatte zuerst geschrieben, die
  Feinheit `netzfeinheit_mm` wirke an gekrümmten Flächen nicht. Das galt nur für eine
  R10-Bohrung. Die Messung an Vollzylindern (Volumenfehler der Haut gegen das CAD-Volumen):

  | Feinheit | R 10 | R 50 | R 100 |
  |---|---:|---:|---:|
  | 2,0 mm | −0,970 % | −0,970 % | −0,970 % |
  | 1,0 mm | −0,970 % | −0,970 % | −0,641 % |
  | 0,5 mm | −0,970 % | −0,641 % | −0,325 % |
  | 0,25 mm | −0,970 % | −0,325 % | −0,166 % |

  Zwei Kriterien greifen, das feinere gewinnt: der feste Winkel von 0,5 rad (relativer
  Fehler konstant, Pfeilhöhe etwa 0,7 % des Radius, also 0,07 mm bei R10) und die lineare
  Abweichung. Die tatsächliche Pfeilhöhe ist etwa die Hälfte des übergebenen Werts. Weil
  `baue_aufgabe` die halbe Voxelkante übergibt, liegt die Haut höchstens etwa ein Viertel
  Voxel von der Rundung entfernt. Der Testteil hat 3 Zylinderflächen und 12 Kreiskanten.
  **Eine Änderung ist nicht nötig.** Die beiden Tests in `tests/test_occ_step.py` halten das
  Verhalten fest (in der OCC-Umgebung).
- Zurückgenommen: Meine Aussage vom 31.10.2026, die Prozesstrennung mache den Gmsh-
  Lizenzblocker kleiner, stimmt nicht. Die Gmsh-Urheber nennen die Integration in
  Closed-Source-Software ausdrücklich nicht erlaubt (`docs/stueckliste.md`); die Architektur
  löst die technische Kopplung, nicht die Lizenzfrage.

### Warum rechnet fTetWild weicher als Gmsh? Fünf Vermutungen geprüft, keine bestätigt (31.10.2026)

Die Vermutung im Abschnitt "Netzvergleich mit der Regelfamilie" (Randbedingungen hängen
am Netz, ε-Hülle) ist geprüft. Sie trägt nicht. Skripte: `spikes/quader_netzvergleich.py`,
`spikes/haut_abweichung.py`, `spikes/rand_toleranz.py`, `spikes/netz_diagnose.py`.

**1. Quader, 60 x 10 x 10 mm, Kragbalken, bekannte Lösung.** Bezug ist ein strukturiertes
Netz (19.200 Tetraeder), c = 4,1536 N*mm bei idealem Lager (Balkentheorie 4,2034, 1,2 % weicher, weil die volle
Einspannung die Querkontraktion festhält). Mit idealer Randbedingung liegen beide
Verfahren bei h = 3, 2, 1,5 und 1 mm zwischen 0,9984 und 1,0012 des Bezugs. **Kein
Netzfehler an ebenen Flächen.** Mit der Programmregel (Band 1 mm) liegt Gmsh bei
0,982 / 0,986 / 0,998 / 0,995, fTetWild bei 0,997 / 0,991 / 0,996 / 0,995, also bis 1,8 %
vom Bezug. Das ist die Wirkung der Regel, nicht des Verfahrens.

**2. Haut.** Die fTetWild-Randknoten liegen im Mittel 0,0001 mm von der Eingabehaut, höchstens
0,09 mm, 95 % genau auf ihr. Volumen 140.121 gegen 140.067 mm3 (+0,04 %),
Randfläche -0,3 %. **Die Geometrie ist es nicht.**

**3. Netzfeinheit.** Auf derselben Haut: c(Gmsh) 8,203 / 8,113 / 8,137 / 7,902 / 7,471
bei h = 3 / 2,5 / 2 / 1,5 / 1,2 mm; c(fTetWild) 8,460 / 8,481 / 8,507 bei 3 / 2,5 / 2 mm.
Der Abstand von 3 bis 5 % schließt sich nicht. **Gmsh konvergiert nicht**: c fällt von 3
auf 1,2 mm um 9 %. Bei einer Verschiebungsrechnung mit festen Randbedingungen müsste c mit
feinerem Netz steigen. fTetWild läuft glatt (+0,6 %), ist aber nur bis 2 mm gerechnet
(bei 1,5 mm reicht der Speicher nicht). Bezug aus dem Voxelmodell: voller 1-mm-Lauf
c = 8,805; Gmsh 2 mm liegt 7,6 % darunter, fTetWild 3,4 %, Gmsh 1,2 mm 15 %. Das
Voxelmodell ist keine Wahrheit; es zeigt die Richtung.

**4. Randbedingungsregel.** Toleranz 0,3 / 0,6 / 1,0 mm: Gmsh 8,617 / 8,396 / 8,137,
fTetWild 9,080 / 8,771 / 8,507, Abstand +5,4 / +4,5 / +4,6 %. Die Toleranz ändert c um
etwa 6 %, bei beiden gleich. Lager- und Lastfläche (Summe der Randfacetten im Band) stimmen
bei beiden Netzen auf 1 bis 4 % überein. Nur Randknoten sperren (statt aller Knoten im
Band): Gmsh 2 mm 8,327, fTetWild 8,981, Gmsh 1,5 mm 8,102. Der Abstand wird größer (+7,9 %),
Gmsh fällt weiter (-2,7 %). **Die Regel erklärt weder den Abstand noch die Drift.**

**5. Elementgüte** (q = 12 (3V)^(2/3) / Summe der Kantenquadrate): Gmsh 2 mm hat
q_min = 0,000, p1 = 0,037, 2,25 % der Elemente unter 0,1 (Splitter). fTetWild hat
q_min = 0,38, p1 = 0,63, kein Element unter 0,1. Das ist ein Befund, aber noch keine
Erklärung: Ob die Splitter c verschieben, ist nicht geprüft.

**Folgerung.**

- Der Unterschied zwischen den Verfahren bleibt unerklärt. Ausgeschlossen sind Netzfehler an
  ebenen Flächen, Haut, Volumen, Randflächen, Bandbreite, Sperren innerer Knoten.
- **Schwerer wiegt die Drift von Gmsh.** Die Nachgiebigkeit des Tetraedernachweises hängt
  bei Gmsh im Bereich 3 bis 1,2 mm um 9 % an der Netzfeinheit. Die bisherige Annahme, Gmsh
  sei der Bezug, ist nicht belegt. Die Abnahmegrenze "2 % gegen das Voxelmodell" lässt sich
  mit diesem Nachweis nicht prüfen.
- Vermutung, nicht gemessen: Die Splitter in den Gmsh-Netzen. Gmsh übernimmt die grobe
  Haut (die Randknotenzahl ist bei 2 und 1,5 mm gleich, 3.129 gesperrte Freiheitsgrade),
  verfeinert nur innen und setzt dazwischen schlechte Elemente.
- fTetWild bleibt weder freigegeben noch ausgeschlossen. Es hat die bessere Elementgüte und
  das glattere c, kostet aber 17,6 GB Spitzenspeicher.

**Nächste Messung (Vorschlag, siehe Nachtrag unten: gemacht):** ein gekrümmtes Bauteil mit bekannter Lösung (Rohr als
Kragarm), mit grober Haut wie im Programm, beide Verfahren bei mehreren Feinheiten, und die
Gmsh-Netze mit Gütesteigerung (`Mesh.Optimize`). Das trennt "Gmsh-Splitter" von "Eigenschaft
des Bauteils".

#### Nachtrag: Rohr als Kragarm mit gekrümmter Haut (`spikes/rohr_netzvergleich.py`)

Rohr R 8 / r 5 mm, L 80 mm, Haut als 24-Eck (Sehnenfehler, Volumen -1,1 % gegen das Kreisrohr),
reguläres Gitter mit 1,3 bis 3,4 mm Kantenlänge, Querkraft 100 N am Ende, Einspannung am
anderen. Balkentheorie mit den Kennwerten des 24-Ecks: c = 3,0501 (Biegung), 3,1924 N*mm mit
Schub (Cowper). Der Maßstab gilt auf etwa 1 bis 2 %, er ist kein Bezug.

| h (mm) | Gmsh ideal | Gmsh + Netgen | fTetWild ideal | Gmsh Regel | fTetWild Regel |
|---:|---:|---:|---:|---:|---:|
| 3 | 3,1629 | 3,1642 | 3,1866 | 3,0077 | 3,0561 |
| 2 | 3,1629 | 3,1642 | 3,1718 | 3,0077 | 3,0296 |
| 1,5 | 3,1629 | 3,1643 | 3,1745 | 3,0077 | 3,0530 |
| 1,2 | 3,1629 | 3,1643 | 3,1693 | 3,0077 | 3,0482 |
| 1 | 3,1629 | 3,1643 | 3,1702 | 3,0077 | 3,0469 |
| Tetraeder Gmsh | 6.395–6.450 | 6.460–6.486 | 5.043–79.686 | | |

("ideal" = Toleranz 1e-3 mm, "Regel" = Band 1 mm wie im Programm.)

Gemessen:

- **Kein Verfahrensfehler an gekrümmten Flächen.** Ideal liegen beide bei 0,991 (Gmsh) und
  0,993 bis 0,998 (fTetWild) der Theorie. fTetWild ist 0,2 bis 0,75 % weicher, mit feinerem
  Netz weniger. Die 3 bis 5 % des Bauteils entstehen hier nicht.
- **Gmsh ignoriert `-clmax` bei dünnen Wänden.** Von 3 bis 1 mm bleibt das Netz bei rund
  6.400 Tetraedern, c ändert sich nicht (3,1629 bis zur vierten Stelle). Die Wand (3 mm)
  besteht nur aus Hautknoten. Für dünnwandige Bauteile bestimmt die Haut die Netzfeinheit,
  nicht die Elementgröße. Das ist ein Befund über den Gmsh-Adapter.
- **Gütesteigerung von Netgen ändert c um 0,04 %.** Die Gmsh-Rohrnetze haben aber keine
  Splitter (q_min 0,33); die Splitter-Vermutung vom Bauteil ist damit hier nicht geprüft.
- **Die Regel ist die größte Einzelwirkung.** Das 1-mm-Band klemmt ein Drittel der 3-mm-Wand
  mit: c sinkt gegenüber idealer Randbedingung um 4,9 % (Gmsh) und 3,6 bis 4,1 %
  (fTetWild). Mit der Regel unterscheiden sich die Verfahren um +0,7 bis +1,6 %, ohne sie um
  +0,2 bis +0,75 %. **Ein Teil des Abstands an einfachen Teilen kommt also doch aus der
  Regel** (Quader: bis 1,8 %), aber er erreicht nicht die 4,5 % des Bauteils.

Der Befund des Bauteils (Gmsh-c fällt bei feinerem Netz um 9 %, Abstand zu fTetWild 3 bis
5 %) tritt am Rohr nicht auf. Unterschied zwischen beiden Fällen: Das Bauteil hat einen
Kern, den Gmsh bei kleinerem h innen verfeinert, während die Haut grob bleibt (die Randknotenzahl
bleibt gleich). Das Rohr hat keinen Kern. Das ist die nächste Vermutung und nicht
gemessen.

## Lagerregel, eigenes Gitter-Netz und Verkaufsfrage (31.10.2026)

Anlass: Die Optimierung soll schneller und genauer werden, und der Tetraedervernetzer soll
verkäuflich sein (Gmsh ist GPL und damit der Hinderungsgrund; fTetWild ist MPL-2.0). Drei
Linien wurden verfolgt: (1) fTetWild als derzeit verkäuflichen Vernetzer behalten, (2) einen
eigenen Erzeuger aus dem Dichte-/Level-Set-Feld bauen, (3) die Lager-/Lastregel prüfen, die
größte gemessene Fehlerquelle (4 bis 6 % in c).

### Zu (3): Die Programmregel verdeckte einen stabilen Abstand von rund 7 bis 8 %

`spikes/rand_regel_vergleich.py` rechnet je Netz die Matrix einmal und vergleicht Regeln für
das Lager (Zylinderauswahl, Radius 2,5 mm, wie die Lochwand). Regeln: `alle` = alle P2-Knoten
im Band (Regel des Programms, 1 mm), `rand` = nur Randknoten im Band, `facette` = alle Knoten
der Randfacetten, deren Mittelpunkt im Band liegt. Die Last nimmt jeweils die Facetten im
selben Band. Voxelreferenz: c = 8,805.

| Netz | alle 1,0 | rand 1,0 | rand 0,3 | facette 0,5 | facette 0,3 |
|---|---|---|---|---|---|
| Gmsh 3 mm | 8,203 | 8,324 | 8,619 | 8,377 | 8,383 |
| Gmsh 2,5 mm | 8,113 | 8,261 | 8,582 | 8,398 | 8,403 |
| Gmsh 2 mm | 8,137 | 8,327 | 8,617 | 8,464 | 8,470 |
| Gmsh 1,5 mm | 7,902 | 8,102 | 8,631 | 8,324 | 8,329 |
| fTetWild 3 mm | 8,460 | 8,974 | 9,076 | 9,040 | 9,059 |
| fTetWild 2,5 mm | 8,481 | 8,979 | 9,077 | 9,039 | 9,058 |
| fTetWild 2 mm | 8,507 | 8,981 | 9,087 | 9,035 | 9,068 |

Gemessen:

- **Unter der Programmregel (`alle`, 1 mm) liegt fTetWild nur 3 bis 5 % über Gmsh, mit der
  Facettenregel sind es 7 bis 8 %.** Die Programmregel klemmt bei fTetWild mehr Knoten
  (3.290 gegen 1.285 bei 3 mm) und drückt c stärker. Sie hat den Abstand also teilweise
  verdeckt, nicht verursacht.
- **Die Facettenregel hängt kaum von der Toleranz ab** (0,5 gegen 0,3 mm: Gmsh +0,1 %,
  fTetWild +0,2 %). Die Programmregel und `rand` hängen stark davon ab (`rand`, Gmsh 3 mm:
  8,324 bei 1,0 gegen 8,619 bei 0,3 mm). Ihre Toleranz ist ein verdeckter Parameter.
- **Gmsh nähert sich fTetWild mit feinerem Netz nicht an.** Facette 0,3: 8,383 / 8,403 / 8,470
  / 8,329 bei 3 / 2,5 / 2 / 1,5 mm, also flach um 8,4, während fTetWild bei 9,06 bleibt. Die
  Vermutung „Gmsh löst die grobe Haut zu steif auf und wird mit Verfeinerung weicher" ist
  damit **nicht bestätigt**: c steigt mit Verfeinerung nicht. Die Ursache des Abstands
  bleibt offen (Gmsh-Netz mit Splittern, q_min 0,000, 2,25 % unter 0,1; fTetWild q_min 0,38).
- **Welches Netz stimmt, ist am Bauteil nicht entschieden.** Die Voxelreferenz 8,805 liegt
  zwischen beiden (Gmsh −4,6 %, fTetWild +2,9 % bei Facette 0,3); sie ist selbst eine
  Näherung (Treppenfläche) und kein Maßstab. Am Rohr liegen beide dagegen bei 0,991 bis 0,998
  der Balkentheorie (siehe Abschnitt davor), der Abstand tritt dort nicht auf.

Folgerung, als Vorschlag (Konzeptänderung, nicht umgesetzt): Die Lagerregel auf die
Facettenregel mit kleiner Toleranz umstellen (Knoten der Randfacetten, deren Mittelpunkt im
Band liegt; Band klein, etwa 0,3 bis 0,5 mm), weil sie unabhängig von der Toleranz ist und
keine Innenknoten klemmt. Vorher mit dem Nutzer abstimmen und `docs/konzept.md` anpassen.

### Zu (2): Eigener Erzeuger „Schneiden und Einrasten" auf dem Kuhn-Gitter

`spikes/gitter_tetraeder.py`: Level-Set φ (vorzeichenbehafteter Abstand zur Haut, positiv
innen) auf einem regelmäßigen Gitter, das um einen festen Zufallsversatz (Seed 12345)
verschoben ist. Jede Zelle wird in 6 Kuhn-Tetraeder zerlegt (Diagonalen nach globaler
Knotennummer, damit die Netze verträglich sind). Gitterknoten, deren Schnitt näher als
α·h (α = 0,3) liegt, rasten auf die Fläche ein, die übrigen geschnittenen Kanten bekommen
einen Schnittknoten; die Fälle (1,0,3), (3,0,1), (2,0,2), (1,1,2), (1,2,1), (2,1,1) sind
tabelliert.

Gemessen am Rohr (Wand 3 mm, 24-Eck-Haut, Kragarm; Theorie 3,1924 N·mm; „ideal" =
Lagerband 1e-3 mm), Verhältnis c zur Theorie:

| h (mm) | Gmsh | fTetWild | eigenes Gitter | Tetraeder Gitter / fTetWild |
|---|---|---|---|---|
| 1,5 | 0,991 | 0,995 | 1,086 | 29.692 / 22.169 |
| 1,2 | 0,991 | 0,993 | 1,048 | 50.697 / 69.599 |
| 1,0 | 0,991 | 0,993 | 1,027 | 83.970 / 86.102 |
| 0,8 | 0,992 | 0,996 | 1,016 | 154.843 / 136.957 |

- **Verträglich und ohne Splitter:** keine Fläche mit mehr als zwei Tetraedern, q_min 0,14
  bis 0,19 (fTetWild 0,55 bis 0,62), kein Tetraeder unter 0,1. Laufzeit Sekunden.
- **Zu weich an der dünnen Wand, nähert sich von oben an:** +8,6 / +4,8 / +2,7 / +1,6 % bei
  h = 1,5 / 1,2 / 1 / 0,8 mm, etwa proportional zu h. Das Volumen fehlt dabei am Rohr (−6,1 %
  bei h = 2 mm, −0,5 % bei 1,2 mm gegen die Haut).
- **Nicht konkurrenzfähig bei gleicher Tetraederzahl:** fTetWild erreicht bei 22.000
  Tetraedern 0,995, das Gitter bei 155.000 erst 1,016. Für dünne Wände (hier 3 mm, h ≈ 1 mm
  nötig) taugt es in dieser Form nicht. Für Wände von mehreren Elementen Dicke ist es nicht
  gemessen (Quader und Bauteil stehen aus).
- Der Befund „zu weich" ist die Richtung, die für die Optimierung gefährlich ist (zu
  optimistische Steifigkeit). Gemessen ist nur das Rohr.

### Zu (1): Entscheidung

fTetWild (MPL-2.0, verkäuflich) ist der vorgesehene Vernetzer. **Im Produktcode steht aber noch
Gmsh:** `nachweis_am_netz` ruft `validation.gmsh.vernetze_tetraeder`, und `gmsh` steht in den
Abhängigkeiten (`export`). fTetWild läuft bisher nur in den Spikes. Der Verkauf ist damit erst
frei, wenn der Nachweis auf fTetWild umgestellt und `gmsh` entfernt ist (STEP-Einlesen:
pythonocc-core, LGPL, laut Stückliste bereits validiert). Offen und Sache des Nutzers: Anfrage bei WIAS (TetGen) oder
GeometryFactory (CGAL) wegen einer kommerziellen Lizenz; die Preise sind unbekannt. Die
Lizenzlage von quartet (ISC) und PARDISO/MKL (ISSL) ist nicht an den Originaltexten
geprüft.

### Arbeitsweise (neu festgelegt)

- Modellwahl: Programmieren immer durch einen Opus-5.5-Unterauftrag mit Aufwand „high",
  alles andere mit Sonnet 5.5 „high" (Gedächtniseintrag `modellwahl-coding-opus-high`).
- Projekt-Skills in `.claude/skills/`: `meilenstein-durchsicht`, `netzvergleich-spike`,
  `lizenzpruefung`. Ein Hook in `.claude/settings.local.json` (nicht eingecheckt) führt nach
  jedem Schreiben einer `.py`-Datei `ruff format` aus.

### Umsetzung der Facettenregel (31.10.2026)

Die Lagerregel des Nachweises am Netz ist auf die Facettenregel umgestellt
(`RAND_TOLERANZ_MM = 0.5` in `validation/am_netz.py`, für Lager und Last; `docs/konzept.md`,
Abschnitt Nachweis). Neue Tests in `tests/test_nachweis_am_netz.py`; kein bestehender Sollwert
hat sich geändert. Gemessen ist die Regel an **einem** Bauteil bei 1 mm Voxelkante, die
Übertragbarkeit auf andere Bauteile und gröbere Häute ist Annahme [A].

Vorgemerkt:

- Die internen Konstanten des Nachweises (`RAND_TOLERANZ_MM`, `NACHWEIS_MINDESTKANTE_MM`,
  `ANTEIL_VOXELKANTE`) stehen noch nicht im Bericht (Abschnitt „Interne Konstanten" listet nur
  Optimierer-Konstanten), obwohl CLAUDE.md das verlangt.
- Die Warnschwelle `ANTEIL_VOXELKANTE` (0,5·h) passt nicht zum festen Band: Bei grober Voxelkante
  (h = 2 mm) liegt die Haut 0,5 bis 1 mm von der Auswahl entfernt ohne Warnung, der Nachweis
  wird dann aber mit Begründung nicht gerechnet.
- Spike-Docstrings (`rand_toleranz.py`, `rand_regel_vergleich.py`) sprechen noch von der „Regel
  des Programms" im alten Sinn; wer sie neu laufen lässt, misst die neue Regel.
- Konzept „Ebene 3" beschreibt noch CalculiX mit DISTRIBUTING COUPLING, gerechnet wird mit
  scikit-fem (schon vorher so).

Nachtrag zum Rohr bei h = 0,6 mm: Gmsh 0,9916 der Theorie (177.632 Tetraeder, q_min 0,003, also
wieder Splitter); fTetWild (580.772 Tetraeder) und das eigene Gitter (338.748) sind **nicht
bewertet**, weil PARDISO bei dieser Größe mit Fehler −2 abbricht (Speicher). Die
Konvergenzreihe des Gitters endet deshalb bei 0,8 mm (+1,6 %).

### Folgepunkte erledigt (01.11.2026)

- Die Nachweis-Konstanten stehen jetzt im Bericht (`validation/am_netz.interne_konstanten`,
  Werte aus den Modulkonstanten gelesen) und im Konzept.
- Die Warnschwelle war kurz durch das Band gedeckelt (`min(ANTEIL_VOXELKANTE * h,
  RAND_TOLERANZ_MM)`); das wurde am selben Tag zurückgenommen, siehe „Deckel zurückgenommen".
- Volle Suite: 2361 bestanden, 1 übersprungen (OCC fehlt in der Umgebung `so`).

Weiter vorgemerkt:

- Nachweis-Konstanten noch nicht im Bericht: `ZIELZAHL_TOLERANZ`, `VOLUMENGRENZE`
  (`validation/netz_vergroebern.py`), `NACHBARLAGEN`; Festigkeitskonstanten stehen nur in der
  Prüfansicht.
- Die neuen Bericht-Zeilen fehlen im Sprachkatalog (`ui/sprache.py`).

### Deckel der Warnschwelle zurückgenommen (01.11.2026)

Der Deckel war ein Fehler: Die Warnung misst, ob das **gedruckte** Teil die Auswahl erreicht
(Eckpunkte von `ergebnis.stl`), das ist unabhängig vom Band des Nachweises. Der Deckel
beanstandete auch Läufe mit `--kein-nachweis`, und scheitert der Nachweis am Band, meldet er
das selbst. Die Schwelle ist wieder `ANTEIL_VOXELKANTE * h` (0,5 · h). Die Meldungen des
Nachweises nennen jetzt Toleranz und Abhilfe („als geschützten Bereich markieren").

Gemessen, warum man das Band nicht einfach weiter macht (Facettenregel, c am Bauteil, Netz
3 mm; `spikes/rand_regel_vergleich.py`):

| Band (mm) | 0,3 | 0,5 | 0,75 | 1,0 | 1,5 |
|---|---|---|---|---|---|
| Gmsh | 8,383 | 8,377 | 8,264 | 8,244 | 8,227 |
| fTetWild | 9,059 | 9,040 | 8,963 | 8,878 | 8,797 |

Ab 0,75 mm verschiebt sich c um 0,9 bis 2,7 %, das Band bleibt bei 0,5 mm. Der Warntext blieb
unverändert, weil es den Zwischenbereich (Abstand 0,5 mm bis 0,5 · h) für die Warnung nicht mehr
gibt. Gemessen an einem Bauteil.

Weiter vorgemerkt: die Konstanten unter „Folgepunkte erledigt" oben (netz_vergroebern,
`NACHBARLAGEN`, Sprachkatalog).

## Nachweis auf fTetWild umgestellt, Gmsh bleibt nur für STEP (01.11.2026)

Anlass: Gmsh (GPL) sperrt den Verkauf, und im Produktcode stand es noch im Nachweis
(`nachweis_am_netz`). Der Nachweis vernetzt jetzt mit fTetWild (MPL-2.0, `pytetwild` 0.4.2,
Adapter `validation/ftetwild.py`, Wheel im selben Prozess, keine Gebühr). Gmsh ist im Code nur
noch für das STEP-Einlesen (`vernetze_step_flaechen`); das folgt als nächster Auftrag
(pythonocc-core, `gmsh` aus den Abhängigkeiten). Neue Abhängigkeiten: `pytetwild>=0.4.2` und
`pyvista>=0.44` (pytetwild lädt es beim Import, führt es aber nur als Extra).

### Gemessen: Nachweis am Beispielbauteil (Entwurf A, 1 mm Voxel, Nachweiskante 2 mm, PARDISO)

| | Gmsh (HEAD) | fTetWild, 3 Läufe | fTetWild ohne Vergröberung, 1 Lauf |
|---|---|---|---|
| c (N·mm) | 8,4638 | 9,0349 / 9,0497 / 9,0369 | 9,0317 |
| Abweichung zum Voxel-FE (8,80485) | −3,87 % | +2,61 / +2,78 / +2,64 % | +2,58 % |
| Auslastung | 0,1953 | 0,0557 / 0,0554 / 0,0552 | 0,0562 |
| Tetraeder | 102.095 | 192.009 / 189.657 / 192.807 | 194.806 |
| Vernetzen | 9,2 s | 132 / 129 / 127 s | 133 s |
| Lösen | 208,8 s | 443 / 453 / 473 s | 457 s |
| Nachweis gesamt | 252,5 s | 621 / 630 / 651 s | 612 s |

Rohdaten und Skript liegen im Scratchpad (`ftet_ms/`, gehen beim Aufräumen verloren, die Zahlen
stehen deshalb hier).

Gemessen:

- **Die Auslastung hängt am Vernetzer: Faktor 3,5** (0,195 mit Gmsh, 0,055 mit fTetWild), bei nur
  6,8 % Unterschied in c. Die Ursache ist **nicht gemessen**; Vermutung, ungeprüft:
  Spannungsspitzen in den Gmsh-Splittern (q_min 0,000). Welcher Wert stimmt, ist offen
  (**geklärt 02.11.2026:** fTetWild, siehe Abschnitt „CalculiX-Referenz für den Nachweis am Netz“). Die
  Eichaussagen der Vorschrift (0,849 bei 2 mm gegen 0,835 bei 1 mm, 24.10.2026) beruhen auf
  Gmsh-Netzen mit der alten Lagerregel und sind **nicht neu gemessen**.
- **Der Nachweis dauert etwa 2,5-mal so lange** (fTetWild liefert bei gleicher Kante 2 mm etwa
  1,9-mal so viele Tetraeder).
- **Die Vergröberung ist mit fTetWild am Bauteil nicht nötig** (c in der Streuung, Auslastung
  +1,1 %, Zeit gleich, spart 27 bis 29 s). Ein Bauteil, ein Lauf ohne Vergröberung; nicht entfernt.
- **fTetWild ist nicht deterministisch und bietet keinen Startwert an** (10-mm-Würfel, h = 2 mm:
  694 bis 831 Knoten, auch mit einem Faden und in frischen Prozessen). Das verstößt gegen die
  Regel „Zufall nur mit festem Seed". Wirkung am Bauteil: c ±0,16 %, Auslastung ±0,9 %.
- **Das Volumen stimmt nur auf die Hülle** (Quader bis 5,7e-5, 24-Eck-Rohr bis 3,3e-4 relativ).
- Das Wheel bringt `mpir.dll` (LGPL-3) ohne Lizenztext und die MSVC-Laufzeit mit
  (`docs/stueckliste.md`).

### Durchsicht

- Ruff sauber; neue Tests `tests/test_ftetwild_adapter.py` (36, darunter Ende-zu-Ende-Nachweis mit
  gesperrtem Gmsh und gesperrtem Subprozess).
- Vorgemerkt: (a) Auslastungsfaktor 3,5 klären und die Vorschrift (Glättung R = h, Zone 3h)
  für fTetWild neu bewerten; (b) Nachweiskante mit fTetWild neu messen (3 mm gegen 2 mm), die
  Konvergenzmessung beruhte auf Gmsh; (c) Vergröberung nach zweiter Messung entfernen; (d) Streuung
  von fTetWild im Bericht ausweisen; (e) Meilensteintexte M3 und Installationsanleitung im Konzept
  nennen noch Gmsh (bewusst nicht eigenmächtig geändert); (f) `validation/__init__.py` lädt noch
  `validation.gmsh`.

## Gmsh aus dem Produkt entfernt, STEP liest OCP (01.11.2026)

Anlass: Gmsh (GPL) sperrte den Verkauf. Nach der Umstellung des Nachweises auf fTetWild steckte es
nur noch im STEP-Einlesen. Jetzt liest `validation/occ_step.py` STEP über **OCP**
(`cadquery-ocp-novtk>=8.0.1.1`, PyPI-Wheel, Wrapper Apache-2.0, OCCT LGPL-2.1 mit Ausnahme) und
sonst nichts. `pythonocc-core` (nur conda-forge, nicht per pip) und der Gmsh-Rückfall entfallen.
Fehlt OCP, bricht das Einlesen mit einer deutschen Meldung ab. Der Gmsh-Adapter liegt als
`spikes/gmsh_adapter.py` (Vergleichswerkzeug, Extra `vergleich`, nicht ausliefern). Unter `src/`
bindet nichts mehr Gmsh oder pythonocc ein (Test `tests/test_kein_gmsh_im_produkt.py`).

### Gemessen: Einlesen von `examples/Test 1.step`

| Pfad | Dreiecke | Flächen | CAD-Volumen (mm³) | Zeit |
|---|---|---|---|---|
| Gmsh, Kante Diag/50 | 8.486 | 9 | 275850,387627 | 1,34 s |
| Gmsh, Kante 0,5 mm | 329.968 | 9 | 275850,387627 | 12,7 s |
| pythonocc über STL | 336 | 9 | 275850,38762664 | 0,094 s |
| OCP direkt | 336 | 9 | 275850,38762664 | 0,017 s |

Volumen, Diagonale (169,55825 mm) und Dreiecke je Fläche gleich pythonocc (belegt im Test gegen
den nachgebauten STL-Weg, bis auf float32 der STL). Gegenüber dem STL-Weg in derselben Umgebung
etwa 2,5-mal schneller (42 gegen 17 ms); der Faktor „60" aus der Vorprüfung hat nicht gehalten.

Funde:

- **Das Netz ändert sich für alle, die bisher den Gmsh-Zweig nutzten:** OCP versteht die
  Netzfeinheit als Sehnenfehler (fester Winkelfehler 0,5 rad), Gmsh als Kantenlänge. Testteil:
  336 statt 8.486 bis 329.968 Dreiecke; Netzvolumen +0,019 % statt +0,003 % gegen das CAD-Volumen.
  Der pythonocc-Pfad verhielt sich schon so. Bei kleinen Radien setzt der Winkelfehler die
  Grenze, nicht die Feinheit.
- **Die Flächennummern laufen jetzt lückenlos ab 0** (pythonocc zählte ab 1, Gmsh ab 0).
- **Das Wheel enthält keine einzige Lizenzdatei,** nur Metadaten „Apache-2.0". LGPL-Text und
  OCCT-Ausnahme sind selbst beizulegen. `cadquery_ocp_novtk.libs` bringt Fremd-DLLs mit
  (FreeImage, LibRaw, OpenEXR, libtiff, libjpeg, libwebp, openjpeg, freetype, MSVC-Laufzeit);
  **ob für FreeImage GPL oder FIPL gilt, ist offen** (`docs/stueckliste.md`, Punkt 15, [A]).
- **Smart App Control ist auf diesem Rechner aus** (Registry `VerifiedAndReputablePolicyState` = 0).
  Ob das Wheel mit SAC im Erzwingen-Modus läuft, ist **nicht geprüft**; die DLLs sind unsigniert.
- Die 14 Tests, die Gmsh als Programm aufriefen (STEP-Kenndaten, Oberfläche, Tetraeder), sind
  entfallen, weil der Produktcode dazu nicht mehr existiert.

### Durchsicht

Volle Suite in `so`: 2411 bestanden, 0 übersprungen (`tests/test_occ_step.py` läuft jetzt auch
in `so`); Ruff sauber. Vorgemerkt: (a) FreeImage-Lizenz klären, Lizenztexte beschaffen und mit dem
Installer ausliefern; (b) SAC-Lauf auf einem Rechner im Erzwingen-Modus; (c) die Regel in
`CLAUDE.md` („Programme (ccx, gmsh) per subprocess") nennt Gmsh noch, gehört dem Nutzer;
(d) `docs/umgebung.md` und `docs/befunde.md` enthalten Gmsh-/pythonocc-Messprotokolle
(historisch, unverändert); (e) die Umgebung `so_occ_venv` wird nicht mehr gebraucht, Gmsh bleibt
in `so` für die Spikes installiert und darf nicht in die Auslieferung.

## Ende-zu-Ende-Lauf mit dem neuen Stapel, 1 mm (01.11.2026)

Programm so, wie es nach den Änderungen vom 01.11. ausgeliefert würde: Facettenregel am Lager,
Nachweis mit fTetWild, STEP über OCP, kein Gmsh im Produkt. Eingabe `examples/Test 1.step`
(Konfiguration wie `examples/.lauf_claude.yaml`, Voxel 1 mm, 50 % Massenreduktion), PARDISO,
Ryzen 5 3600 mit 24 GB. Ein Lauf, keine Wiederholung.

### Gemessen

| | Lauf vom 29.10. (frische Hierarchie) | Lauf vom 01.11. |
|---|---:|---:|
| Elemente / freie Freiheitsgrade | 318.087 / 1,0 Mio. | 318.087 / 1.004.676 |
| Gesamtzeit Optimierung, 150 Iterationen | 12.505 s (3,47 h) | 10.836 s (180,6 min) |
| mittlere Zeit je Iteration | rund 83 s | rund 72 s |
| Nachgiebigkeit im Voxelmodell (N·mm) | 8,7940 | 8,7961 |
| Volumenanteil | 0,49998 | 0,49999 |
| Grauanteil | 3,66 % | 3,76 % |
| höchste Auslastung (Optimierungsmodell) | 0,0475 | 0,047 |

Nachbearbeitung und Prüfung (nur 01.11.):

- Nachgiebigkeit 5,552 → 8,796 N·mm (1,58-fach weicher), Masse 289,96 → 147,93 g.
- Nach der Schwelle und dem Einsetzen der CAD-Geometrie: Netzvolumen 140.133 mm³ gegen 140.888 mm³
  Ziel (−0,5 %), Masse 147,14 g.
- Festigkeitsprüfung am binarisierten Ergebnis: Auslastung 0,047 (Bereich 0,046 bis 0,054 über die
  drei Materialwerte). Die Kennwerte sind **angesetzt**, nicht gemessen: keine belastbare Aussage.

Nachweis am fertigen Netz (fTetWild, Kante 2 mm, mit Vergröberung):

| | Voxelmodell | Netz | Abweichung |
|---|---:|---:|---:|
| Nachgiebigkeit (N·mm) | 8,74 | 9,034 | +3,37 % |
| Auslastung | 0,0472 | 0,0564 | +19,5 % |

196.234 Tetraeder, 898.356 Freiheitsgrade, 575,8 s (Vernetzen und Lösen zusammen; die
Aufteilung gibt die Ausgabe nicht her).

Urteil: **beanstandet**. Schritte Nachbearbeitung, Netzprüfung, Erreichbarkeit, Festigkeit und
Netznachweis bestanden. Beanstandet sind eine Brückenstelle und 0,71 % der geschnittenen Fläche
unter der Mindestdicke von 3 mm (371 Stellen in 375 Schichten).

### Einordnung

- **Gemessen:** Die Laufzeit je Iteration liegt 13 % unter dem Lauf vom 29.10.; die Nachgiebigkeit
  stimmt auf 0,03 % überein. Ob der Zeitgewinn vom Programm oder von der Rechnerlast kommt, ist
  **nicht getrennt** (ein Lauf je Stand, kein Wiederholungslauf).
- **Gemessen, bestätigt:** Nachgiebigkeit (+3,37 %) und Auslastung (0,0564) des Nachweises
  liegen im Bereich der drei fTetWild-Läufe vom selben Tag (c +2,6 bis +2,8 %, Auslastung 0,055 bis
  0,056). Der Wert gegen das Voxelmodell ist hier auf die eingesetzte CAD-Geometrie (8,74) bezogen,
  nicht auf 8,80485 wie in der früheren Tabelle; die Prozentzahlen sind deshalb nur ungefähr
  vergleichbar.
- **Nicht geklärt:** Der Faktor 3,5 der Auslastung zwischen Gmsh (0,195) und fTetWild (0,055) ist
  weiter ohne Ursache. Dieser Lauf zeigt nur, dass fTetWild stabil bei 0,055 bis 0,056 liegt und
  gegen das Voxelmodell (0,047) um 19,5 % höher. Welcher Wert dem Bauteil näher kommt, entscheidet
  erst eine unabhängige Referenz (CalculiX am Bauteil). **Erledigt 02.11.2026:** fTetWild liegt der
  Referenz am nächsten, Gmsh war falsch (Abschnitt „CalculiX-Referenz für den Nachweis am Netz“).
- **Nicht geklärt:** Die Brücken- und Mindestdickenbeanstandung. Sie ist am Beispielbauteil
  schon im 3-mm-Lauf aufgetreten (2 Brücken, 1,11 %) und bei 1 mm kleiner; ob das Bauteil oder die
  Prüfung die Ursache ist, ist nicht untersucht.
- Der Nachweis bleibt mit der Warnung des Programms versehen: Vorschrift (Glättung R = h, Zone 3h)
  für fTetWild nicht geeicht, fTetWild nicht deterministisch (Streuung der Auslastung ±0,9 %).

## Profil einer 1-mm-Iteration (01.11.2026)

Skript `spikes/iteration_profil.py`, Produktpfad `fuehre_lauf_aus` mit den Argumenten von
`projekt.rechne_projekt` (Festigkeitsbedingung, Warmstart, Suchtoleranz 1e-4, Hierarchie wird nicht
gehalten). Beispielbauteil, 318.087 Elemente, 270.525 Variablen, 1,009 Mio. Freiheitsgrade. Je Zustand
7 Iterationen, die erste verworfen, Mittel über 6; Zeitmessung mit `perf_counter` an den
Methodengrenzen (cProfile hätte die vielen kleinen NumPy-Aufrufe verzerrt). Kontrolllauf ohne
Messpunkte: Abweichung −0,5 % und +0,5 %, im Rauschen.

| Posten (s je Iteration) | (a) Anlauf, p = 1, β = 1 | (b) spät, p = 3, β = 16 |
|---|---:|---:|
| AMG-Aufbau (Hierarchie) | 20,62 (34,4 %) | 21,28 (35,4 %) |
| Lösen Zustand (CG) | 17,00 (28,3 %) | 20,01 (33,3 %) |
| Lösen Adjungierte | 7,46 (12,4 %) | 3,76 (6,2 %) |
| Kette rückwärts, davon Brücken | 9,68 (16,1 %), 9,46 | 9,63 (16,0 %), 9,41 |
| Kette vorwärts | 2,13 (3,5 %) | 1,96 (3,3 %) |
| MMA (ein `subsolv` je Iteration) | 1,48 (2,5 %) | 1,85 (3,1 %) |
| FE-Aufbau (SIMP, Assemblierung) | 1,13 (1,9 %) | 1,17 (1,9 %) |
| Festigkeit ohne Lösen | 0,39 (0,6 %) | 0,38 (0,6 %) |
| Rest (Nachgiebigkeit, Grauanteil, Schleife) | 0,13 | 0,12 |
| **Iteration ungestört** | **60,34 s** | **59,84 s** |

Krylov-Schritte je Lösung: Zustand 17,8 (a) und 21,7 (b, steigend von 14 auf 30), Adjungierte 7,2
und 3,2. Ein Krylov-Schritt kostet rund 0,95 s.

### Befunde

- **Der AMG-Löser ist rund 70 % der Iteration:** 21 s Hierarchieaufbau (ein Drittel, in beiden Phasen
  gleich, entspricht den 20,75 s im Kommentar in `lauf.py`) und 20 bis 24 s CG. Die Messung stützt den
  Hebel „Löser“, nicht den Hebel „Kette“.
- **Berichtigung:** In meiner Antwort vom selben Tag und in der Zeile der Merkliste stand „Hierarchie
  halten ×1,125“ als genommener Hebel. Das stimmt nicht: Das Produkt hält die Hierarchie nicht, weil
  der volle Lauf damit 34,56 % langsamer war (29.10.2026, 16.827 s gegen 12.505 s). Der Faktor 1,125
  kam aus vier Iterationen. Der Hebel „Hierarchie wiederverwenden“ ist also **nicht** genommen,
  sondern an der wachsenden Krylov-Zahl gescheitert.
- **Brücken-Rückwärtsweg unverändert:** 9,46 s (27.10.: 9,13 s), 16 % der Iteration, der Rest der
  Kette zusammen unter 0,4 s. Mikrooptimierungen sind ausgeschöpft (27.10.); der Hebel ist ein
  anderer Algorithmus.
- **MMA kostet 2,5 bis 3,1 %**, rund 4 min von etwa 150 min. Kein Hebel; die Lücke vom 25.10. ist
  geschlossen.
- **Festigkeitsauswertung ohne Lösen: unter 0,4 s**, kein Hebel.
- **Die späte Phase wird teurer durch die Krylov-Zahl,** nicht durch die Kette: Zustandslösung 14 bis
  30 Schritte, Iteration 52 bis 67 s. Der Lauf-Mittelwert von 72 s kommt aus den Phasen mit p- und
  β-Sprüngen (einzelne Iterationen 80 bis 90 s, eine mit 123 s bei Iteration 100).
- Gegenüber den 99 s vom 27.10. liegt die Iteration bei 60 s; der Gewinn steckt im Lösen
  (Suchtoleranz, Warmstart), nicht in der Kette.

### Gemessen und angenommen

Alle Sekunden der Tabelle sind gemessen, die „Rest“-Zeile ist eine Differenz. Abgeleitet sind die
Kosten je Krylov-Schritt (0,95 s) und der feste Anteil je Lösung (0,06 s). Spät (b) beruht auf nur
6 Iterationen mit großer Streuung. Das Schreiben des Checkpoints (alle 10 Iterationen, 25 MB) ist
nicht enthalten.

### Was daraus folgt (Vorschläge, nichts davon gebaut)

1. **Hierarchie nur dann neu bauen, wenn die Krylov-Zahl steigt** (statt immer oder nie): Der Aufbau
   ist ein Drittel der Iteration. Das 34,56 %-Ergebnis spricht gegen blindes Halten, nicht gegen eine
   Regel, die nachbaut, sobald die CG-Schritte über einer Schwelle liegen. Zuerst messen, wie die
   Krylov-Zahl über die Haltedauer wächst.
2. **Aufbau der Hierarchie selbst billiger machen** (gröbere Glättung, Parameter von pyamg,
   `spikes/amg_parameter.py` und `spikes/amg_float32.py` haben dazu schon gemessen): vor einem
   Neubau die vorhandenen Spike-Ergebnisse nachlesen.
3. Geometrischer Multigrid-Löser: bleibt die große Planungsaufgabe; würde Aufbau und CG ersetzen.
4. Brücken-Rückwärtsweg: nur mit neuem Algorithmus, höchstens 16 %.

## Gehaltene AMG-Hierarchie mit Deckel: gemessen, bleibt aus (02.11.2026)

Anlass: Der volle Lauf mit gehaltener Hierarchie war am 29.10. um 34,56 % langsamer (16.827 gegen
12.505 s). Die gespeicherten Verläufe (`ergebnisse/amg_150_*_verlauf.jsonl`) zeigen: 141 von 154
Iterationen waren **schneller** (68,8 s gegen 80,0 s), 13 Ausreißer (Summe 7.036 s) trugen die
Verlangsamung, vor allem nach β-Sprüngen (Iteration 51: 2.059 s, 75: 1.610 s, 101: 1.002 s).

### Mechanismus (gemessen am Kragbalken, 15.717 Freiheitsgrade, `spikes/halten_lauf.py` nicht beteiligt)

- Mit Suchtoleranz 1e-4 **scheitert** das CG mit alter Hierarchie nicht, es kommt an: 1.304 Schritte
  statt 13. Der Rückfall in `_ueberwache` greift nie; es wird nur hundertmal so teuer. Bei rund 0,95 s
  je Schritt passen die Ausreißer des Laufs zu 1.000 bis 2.000 Schritten (abgeleitet, nicht im Lauf
  gemessen).
- Mit Toleranz 1e-8 läuft das CG bis 2.000 Schritte und scheitert; dann greift der Rückfall.
- Weder `scipy.sparse.linalg.cg` noch `pyamg.solve` werfen bei `maxiter`; die Fehlermeldung kommt allein
  aus der Residuumprüfung in `AmgLoeser.solve`.

### Änderung

`fem/loeser.py`: `DECKEL_FAKTOR = 3.0` und `DECKEL_UNTERGRENZE = 30`. Eine gehaltene Hierarchie
bekommt höchstens das Dreifache der Krylov-Zahl nach frischem Aufbau (mindestens 30 Schritte); reißt
der Deckel, baut der vorhandene Rückfall einmal frisch. Frisch gebaute Hierarchien und der Standard
`hierarchie_halten=False` bleiben unverändert. Tests in `tests/test_hierarchie_halten.py`
(drei Tests rot vor der Änderung, danach grün).

### Voller 1-mm-Lauf, gehalten mit Deckel, gegen den frischen Lauf vom 01.11.

Gleiche Konfiguration, ein Lauf je Variante, Rechnerlast nicht kontrolliert.

| | frisch (01.11.) | gehalten mit Deckel (02.11.) |
|---|---:|---:|
| Optimierung, 150 Iterationen | 180,6 min | 181,7 min (+0,6 %) |
| Nachgiebigkeit, Voxelmodell (N·mm) | 8,7961 | 8,7932 (−0,03 %) |
| Grauanteil | 3,76 % | 3,66 % |
| längste einzelne Iteration | 154 s | 156 s |
| Nachweis: Nachgiebigkeit (N·mm) | 9,034 | 9,021 (−0,14 %) |
| Nachweis: Auslastung am Netz | 0,0564 | 0,0548 (−2,8 %) |
| Nachweis: Dauer | 576 s | 539 s |
| binär andere Zellen (Schwelle 0,5) | -- | 927 von 318.087 (0,29 %) |

Rückfälle: 32 von 142 Lösungen mit gehaltener Hierarchie (23 %).

Zeit nach Phasen (Mittel je Iteration, frisch gegen gehalten): Iteration 0 bis 39 60 bis 74 gegen
49 bis 69 s (gehalten schneller), 40 bis 89 und 100 bis 109 gehalten 10 bis 20 % langsamer, ab 120
49 bis 64 gegen 55 bis 67 s (gehalten schneller). Die Summe gleicht sich aus.

### Bewertung gegen die vorab festgelegten Maßstäbe

1. Laufzeit unter dem frischen Lauf: **nicht erfüllt** (+0,6 %).
2. c auf 0,1 %: erfüllt (−0,03 %).
3. Auslastung im Nachweis im Rahmen der fTetWild-Streuung (±0,9 %, an einem Entwurf gemessen): −2,8 %
   liegt knapp außerhalb; Dichtefeld 0,29 % binär verschieden. Nicht weiter verfolgt, weil Maßstab 1
   scheitert.

**Entscheidung:** `hierarchie_halten` bleibt `False`. Der Deckel bleibt im Code, weil er die
schlimmsten Fälle (Ausreißer von 1.000 bis 2.000 s) für jeden begrenzt, der die Option einschaltet.
Der Befund vom 29.10., die gehaltene Variante habe eine „doppelt so hohe Auslastung" (0,213 gegen 0,098),
beruhte auf dem Gmsh-Nachweis und ist nicht belastbar; mit fTetWild liegen beide Läufe bei 0,055 bis
0,056.

### Vorgemerkt

- Warum 23 % der Lösungen am Deckel reißen und die Mitte des Laufs langsamer wird, ist nicht
  untersucht. Vermutung (ungeprüft): `_krylov_frisch` stammt oft aus einer späten Lösung mit gutem
  Startvektor und macht den Deckel zu eng; ein Deckel aus der ersten Lösung nach Aufbau oder ein
  Neubau genau an β- und p-Sprüngen wären die Hebel. Ob das die Mitte rettet, ist offen.
- Zeitgewinn im Idealfall (alter Lauf ohne Ausreißer): −14 %, also gut eine halbe Stunde von drei.
  Der große Hebel bleibt der geometrische Multigrid-Löser.

## CalculiX-Referenz für den Nachweis am Netz (02.11.2026)

Anlass: Der Faktor 3,5 der Auslastung zwischen dem früheren Gmsh-Nachweis (0,195) und fTetWild (0,055)
war ohne Ursache, und es war offen, welcher Wert dem Bauteil näher kommt. Skript:
`spikes/calculix_referenz.py` (Modi quader, netze, gmsh, programm, ccx, ccx-iter, tabelle).
CalculiX 2.23 (`ccx.exe` in der Umgebung `so`), C3D10, Aufruf per Argumentliste. Beispielbauteil,
Entwurf A, Last 100 N in z, Material Bambu ABS. Die Rohdaten lagen im Scratchpad und gehen verloren;
die Zahlen stehen deshalb hier.

### Was die Referenz ist und was nicht

- **Gemessen: Das Programm rechnet im Nachweis keine linearen Tetraeder.** fTetWild liefert lineare
  Netze, `baue_basis(..., ordnung=ORDNUNG)` macht daraus P2 (`ORDNUNG = 2` in `validation/am_netz.py`).
  Das ist derselbe Ansatzraum wie C3D10. Auf demselben Netz stimmen Programm und CalculiX überein:
  Verschiebung relativ 1e-7, Spannung je Komponente unter 1,1e-7 (2 mm, SPOOLES). Der iterative
  Löser von CalculiX weicht bei 2 mm um 3e-4 (Verschiebung) bzw. 7e-4 (Spannung) ab.
- Die Referenz ist deshalb **unabhängig im Löser und in der Konvergenz über h, nicht im Vernetzer**:
  Sie rechnet selbst auf fTetWild-Netzen. Ob die konvergierte fTetWild-Lösung das Bauteil jenseits
  der Haut trifft, zeigt sie nicht.
- Randbedingungen: dieselben Knoten und derselbe konsistente Lastvektor wie im Programm (Facettenregel,
  `RAND_TOLERANZ_MM = 0,5`), als `*BOUNDARY` und `*CLOAD`. Gleichgewicht der Resultierenden:
  Kraftrest bei SPOOLES höchstens 8,4e-5 N, beim iterativen Löser höchstens 0,021 N.
- Kontrolltest Quader mit den Bambu-ABS-Werten (ENGINEERING CONSTANTS): Zug in x ergibt E = 2200,00002 MPa
  und Querkontraktion 0,3500000, Zug in z E = 1960,0003 MPa und 0,3118182 (= nu13·E3/E1); das Programm trifft
  dieselben Werte auf 1e-14. Die Konvention nu13 (Kontraktion in z bei Zug in x) ist damit auch in CalculiX bestätigt.

### Gemessen: Tabelle (gleiche gespeicherte Netze je Zeile)

c = F·u ohne 1/2. „geglättet“ = Vorschrift des Programms (R = 1 mm, Zone 3 mm).

| Netz | Löser | Tetraeder | Freiheitsgrade | c (N·mm) | geglättet | roh bewertbar | Zeit gesamt s |
|---|---|---:|---:|---:|---:|---:|---:|
| fTetWild 3 mm | CalculiX = Programm | 83.266 | 403.683 | 9,0071 | 0,0557 | 0,0557 | ccx 46, Programm 295 |
| fTetWild 2 mm | CalculiX = Programm | 198.733 | 909.549 | 9,0229 | 0,0561 | 0,0565 | ccx 213, Programm 762 |
| fTetWild 1,5 mm | ccx iterativ | 413.312 | 1.825.416 | 9,0352 | 0,0565 | 0,0554 | 781 |
| fTetWild 1,25 mm | ccx iterativ | 704.720 | 3.057.207 | **9,0404** | **0,0554** | 0,0557 | 2175 |
| Gmsh 3 mm | CalculiX = Programm | 32.794 | 163.551 | 8,4031 | 0,1516 | 0,1979 | ccx 16, Programm 116 |
| Gmsh 2 mm | CalculiX = Programm | 102.231 | 482.184 | 8,4399 | 0,2521 | 0,2521 | ccx 74, Programm 362 |
| Gmsh 1,5 mm | ccx SPOOLES | 232.129 | 1.056.987 | 8,2224 | 0,5540 | 0,5540 | 302 |

SPOOLES stürzt bei 1,8 Mio. Freiheitsgraden (fTetWild 1,5 mm) nach rund 12 min bei 14,4 GB ab;
ab dort rechnet das Skript mit `*STATIC, SOLVER=ITERATIVE CHOLESKY` (bei 2 mm gegen SPOOLES geprüft: c gleich
auf 5 Stellen, Auslastung 0,05614 gegen 0,05615). Das Programm-FE lief bei 1,5 und 1,25 mm nicht (schon bei 2 mm
18,6 GB Prozessspitze, über mehrere Netze im selben Prozess).

### Befund

- **fTetWild konvergiert.** c: 9,0071, 9,0229, 9,0352, 9,0404; Schritte +0,18 / +0,14 / +0,06 %, das
  Kriterium (unter 1 % zwischen den letzten beiden Netzen) ist erfüllt. Auslastung 0,0554 bis 0,0565
  (Band ±1 %), ohne Trend.
- **Gmsh konvergiert nicht** (c 8,40 / 8,44 / 8,22; Auslastung 0,15 / 0,25 / 0,55) und taugt nicht als
  Referenz. Das geglättete Maximum sitzt bei allen drei Feinheiten auf einem Splitter (q = 1,4e-5 bis
  2,2e-5, am Rand y = 25) und wächst mit feinerem Netz. Ohne Elemente mit q < 0,1 fällt es auf
  0,079 / 0,074 / 0,080, bleibt aber 30 bis 40 % über fTetWild.
- Gegen die Referenz (CalculiX auf fTetWild 1,25 mm, c = 9,0404, Auslastung 0,0554, Band 0,0554 bis 0,0565):

| Wert | c | Abstand | Auslastung | Abstand |
|---|---:|---:|---:|---:|
| Nachweis des Programms (fTetWild, Lauf 01.11.) | 9,034 | −0,07 % | 0,0564 | +1,8 % (im Band) |
| früherer Gmsh-Nachweis | 8,4638 | −6,4 % | 0,1953 | +252 % (Faktor 3,5) |
| Voxel, CAD eingesetzt | 8,74 | −3,3 % | 0,047 | −15 % |
| Voxel, Dichtefeld | 8,7961 | −2,7 % | – | – |

- *Nachtrag 03.11.2026:* Die Zeilen „Voxel“ der Tabelle sind überholt durch den Abschnitt „Voxel gegen echte
  Geometrie“: Die „−15 %“ der Auslastung verglichen verschiedene Zonen (Netz Zone 3 mm, Voxel Lagenzone); bei
  gleicher mm-Zone (4 mm) ist es −4,2 % bei 1 mm. Voxel-c der STL bei 1 mm: 8,7344 (−3,38 %).
- **Der Gmsh-Nachweis war falsch, nicht der fTetWild-Nachweis** (für dieses Bauteil). Frühere Aussagen,
  die auf Gmsh-Netzen beruhen, gelten nicht unbesehen: die Eichung der Vorschrift (0,849 gegen 0,835, 24.10.2026),
  die Konvergenz der Nachweiskante und die „doppelte Auslastung“ der gehaltenen Hierarchie (29.10.).
- Bei diesem Bauteil liegt schon die 3-mm-Kante nahe an der Referenz: c −0,37 %, Auslastung 0,0557
  (+0,6 %), Programm-Nachweis 295 s statt 762 s bei 2 mm. Das ist **ein Bauteil, ein Entwurf**; nicht
  verallgemeinert.

### Gemessen und nicht gemessen

**Nicht gemessen:**

- Warum die Gmsh-Netze bei gleichem Volumen (140.133 bis 140.242 mm³) 7 bis 9 % steifer rechnen
  (c 8,2 bis 8,4 gegen 9,0). Die Hautnähe der Gmsh-Randzone oder die Splitter sind Vermutungen.
- Ob genau der Splitter-Mechanismus die 0,1953 des früheren Laufs erzeugt hat: jenes Netz wurde nicht
  nachgerechnet (mein Gmsh-2-mm-Netz gibt 0,252).
- Ob die konvergierte fTetWild-Lösung das Bauteil trifft; ein zweiter, splitterfreier Vernetzer als
  Gegenprobe fehlt.

**Auffälligkeiten:**

- Gmsh erzeugt je Netz genau ein Tetraeder mit Volumen 0; mit ihm wird das System singulär (NaN). Das
  Skript entfernt es. Wie der frühere Gmsh-Nachweis damit umging, ist offen (Code ist entfernt).
- Die Glättung mit R = 1 mm greift bei groben Netzen kaum: Median 2 / 3 / 5 / 7 / 19 Nachbarn bei
  Gmsh 3 / fTetWild 3 / fTetWild 2 / Gmsh 1,5 / fTetWild 1,25 mm. Bei den Gmsh-Netzen 2 und 1,5 mm ist
  „geglättet“ gleich „roh“. Die Vorschrift (R = h, Zone 3h) ist für fTetWild weiter nicht geeicht.
- Das Maximum über alle Elemente (0,14 bis 0,17) sitzt in der Lager-/Lastzone und wird von der Vorschrift
  ausgenommen.
- fTetWild-Speicher ist kein Engpass (1,3 GB bei 1,5 mm, 2,0 GB bei 1,25 mm); die 17,6 GB aus dem Skill
  `netzvergleich-spike` trafen hier nicht zu.
- Programm-FE (PARDISO) ist bei 0,9 Mio. Freiheitsgraden langsamer als ccx mit SPOOLES (418 s gegen
  194 s Lösezeit) und braucht deutlich mehr Speicher; ob das an der Zusammenstellung (scikit-fem) oder an
  PARDISO liegt, ist nicht untersucht.

### Durchsicht

1. **Analyse.** Produktcode unverändert; nur ein Spike und diese Messung. Gemessen: Äquivalenz
   Programm/CalculiX auf demselben Netz, Konvergenz der fTetWild-Reihe, Nichtkonvergenz von Gmsh.
   Angenommen bleibt: dass die fTetWild-Reihe das Bauteil trifft (ein Vernetzer); Streuung der Auslastung
   ±0,9 % stammt aus früherer Messung und deckt sich mit dem Band ±1 %.
2. **Aufräumen.** Das Skript ist das einzige Ergebnis; Scratchpad-Netze und -Logs werden nicht aufgehoben.
   Der Vermerk „CalculiX am Bauteil“ (Abschnitt 01.11., Ende-zu-Ende-Lauf) ist damit erledigt.
3. **Optimierung.** Nicht Gegenstand.
4. **Richtigkeit.** `ruff check` und `ruff format --check` am Skript sauber. `python -m pytest` nicht neu
   gelaufen, weil kein Produktcode geändert wurde.

### Vorgemerkt

- (a) Die Gmsh-gestützten Eichaussagen (Vorschrift R = h und Zone 3h, Nachweiskante 3 mm gegen 2 mm) mit
  fTetWild neu messen; die Kante 3 mm sieht hier gleichwertig aus und spart rund 60 % Zeit.
- (b) fTetWild-Streuung im Bericht ausweisen (schon vorgemerkt).
- (c) Zweite, splitterfreie Gegenprobe zum Vernetzer nur, wenn eine Entscheidung davon abhängt.

## Geometrischer Multigrid, Stufe 0 und 1: Abnahme erfüllt (02.11.2026)

Plan: `docs/plan_multigrid.md`. Stufe 0 (Quelle) und Stufe 1 (Prototyp als Spike) waren freigegeben,
Stufe 2 (Einbau) ist es nicht. Skript: `spikes/mg_prototyp.py` (Unterbefehle `zustaende`, `klein`,
`messen`, `auswerten`). Kein Produktcode geändert.

### Stufe 0: Quelle

Amir, Aage, Lazarov (2014) wurde in der Autorenfassung im Volltext gelesen (21 Seiten, Text
ausgelesen); Eintrag in `docs/quellen_und_primaerliteratur.md`, Abschnitt 9. **Nicht gelesen:**
Verlagsfassung, Abbildungen (nur Unterschriften), der MATLAB-Anhang (fehlt in der Autorenfassung).

- Grobgitter: **Galerkin** K_c = PᵀKP mit P aus der FE-Interpolation; **keine** Neudiskretisierung,
  keine Steifigkeitsmittelung.
- Glätter: ein Schritt gedämpftes Jacobi vor und nach der Grobkorrektur, ω = 0,8 (2D) und 0,6 (3D).
  V-Zyklus als Vorkonditionierer in CG, 2 bis 5 Stufen, gröbste Stufe direkt.
- Kontrast E_max/E_min bis 1e9 getestet; die Schrittzahl steigt bis 1e3 und bleibt darüber fast gleich.
  Eine Regularisierung der Grobstufe wird nicht beschrieben.
- Alle Beispielgitter sind durch 2^(Stufen−1) teilbar; zu ungeraden Maßen steht dort nichts. Unser
  Gitter liegt außerhalb dessen, was die Quelle zeigt.
- Die im Kommentar bei `SUCHTOLERANZ` (`fem/loeser.py`) zitierten „364 auf 183 s" stimmen, entstehen
  aber mit dem Sensitivitätskriterium der Arbeit, nicht mit einer festen Residuumtoleranz. Der Kommentar
  ist **nicht geändert** (vorgemerkt).

### Stufe 1: Messgrundlage

- Drei echte 1-mm-Zustände über den Produktpfad (`fuehre_lauf_aus`): früh (Iteration 3, p = 1, β = 1,
  Grauanteil 0,965), Mitte (Iteration 60, p = 3, β = 4, 0,181), spät (Checkpoint `amg_150_frisch`,
  Iteration 150, p = 3, β = 16, 0,037). Matrix, rechte Seite und Warmstart von Zustand und Adjungierter
  aus dem Produktlauf mitgeschnitten; die nachgebaute Matrix weicht um 0,0 ab.
- AMG und Multigrid nacheinander im selben Prozess, AMG vorher und nachher; Galerkin- und AMG-Läufe
  dreifach, Neudiskretisierung und AMG-Kontrolllauf je einmal. Drift des AMG-Kontrolllaufs: Mitte bis
  +9 %, spät unter 1 %.
- Die Mehrgitterstufen: 153×27×77 → 77×14×39 → 39×7×20 → 20×4×10 (gröbste Stufe 3.465
  Freiheitsgrade, `splu`). Ungerade Maße: Aufrunden mit abgeschnittenem Rand, trilineare Prolongation.

### Gemessen (Aufbau plus beide Lösungen bei 1e-4 mit Warmstart; CG-Schritte Zustand/Adjungierte)

| Zustand | Variante | Aufbau s | CG 1e-4 warm | gesamt s | Anteil AMG | CG 1e-8 kalt | je Anwendung s |
|---|---|---:|---|---:|---:|---|---:|
| früh | AMG | 24,29 | 18/7 | 53,52 | 100 % | 40/33 | 1,01 |
| früh | Galerkin + Jacobi 2 | 3,39 | 9/5 | 10,63 | 20 % | 20/15 | 0,43 |
| früh | Galerkin + Tschebyschow 2 | 3,33 | 7/6 | 10,15 | 19 % | 15/13 | 0,42 |
| früh | Galerkin + Tschebyschow 3 | 3,35 | 6/4 | 10,65 | 20 % | 12/9 | 0,63 |
| Mitte | AMG | 22,76 | 21/8 | 53,52 | 100 % | 66/51 | 0,85 |
| Mitte | Galerkin + Jacobi 2 | 3,27 | 19/7 | 16,04 | 30 % | 49/40 | 0,40 |
| Mitte | Galerkin + Tschebyschow 2 | 3,14 | 18/7 | 15,22 | 28 % | 43/34 | 0,39 |
| Mitte | Galerkin + Tschebyschow 3 | 3,22 | 14/6 | 17,04 | 32 % | 38/30 | 0,59 |
| spät | AMG | 18,90 | 21/1 | 39,92 | 100 % | 83/64 | 0,80 |
| spät | Galerkin + Jacobi 2 | 2,80 | 26/3 | 14,17 | 35 % | 90/59 | 0,32 |
| spät | Galerkin + Tschebyschow 2 | 2,82 | 22/2 | 12,40 | 31 % | 70/48 | 0,33 |
| spät | Galerkin + Tschebyschow 3 | 2,79 | 18/2 | 13,91 | 35 % | 59/40 | 0,49 |
| alle | Neudiskretisierung (Jacobi 2, Tschebyschow 3) | 1,7 bis 2,1 | indefinit nach 0 bis 3 Schritten | – | – | indefinit | – |

(Streuung über drei Läufe: Aufbau und Gesamtzeit je höchstens ±0,3 s bei Galerkin, bei AMG Mitte
±1,5 bzw. ±3,9 s; Rohdaten waren im Scratchpad.)

- **Neudiskretisierung scheitert in allen drei Zuständen:** der Vorkonditionierer ist indefinit, auch im
  fast grauen Frühzustand. Auf kleinen Gittern konvergierte sie, aber langsam. **Warum, ist nicht
  untersucht** (Vermutung, ungeprüft: stellenweise zu weicher Grob-Operator an den Halbelementen des
  abgeschnittenen Rands, durch die Sperrregel oder an dünnen Strukturen). Nicht weiter getunt, weil
  Galerkin elementweise nur 1,5 s kostet.
- **Elementweises Galerkin ist exakt PᵀKP** (1e-16 auf kleinen Gittern, 6e-16 auf 1 mm; das
  Sparse-Produkt PᵀKP kostet auf Stufe 1 allein 2,0 bis 2,2 s). Aufbau Galerkin 2,8 bis 3,4 s: Grobmatrizen
  1,53 s, Spektralradien (Lanczos, 12 Schritte, Keim `LOESER_KEIM`) 1,02 s, Diagonalen 0,16 s, Grobzerlegung
  0,07 s; dazu einmalig je Aufgabe 1,99 s für Muster und Prolongationen.
- **Gesperrte Freiheitsgrade** (Facettenregel) kommen bei Galerkin über die genullten Zeilen von P an; tote
  Grob-Freiheitsgrade erhalten 1 auf der Diagonalen.
- **Korrektheit** gegen die direkte Lösung auf 7×5×9, 11×3×5 und 13×9×7 mit Hohlräumen (E_min = 1e-9) und
  Teilflächenlager: relativer Fehler unter 2e-15, Residuum unter 1e-10.
- **Jacobi-Dämpfung:** λ_max(D⁻¹A) liegt auf der feinsten Stufe bei rund 4,1; Amirs ω = 0,6 ergibt
  ω·λ ≈ 2,5 > 2 und ist für unser anisotropes Material instabil. Verwendet wurde ω = 4/(3 λ_max).
- **Residuen** gegen die echte Matrix: bei Ziel 1e-4 alle zwischen 2,4e-5 und 9,8e-5, bei 1e-8 zwischen
  6e-9 und 9,6e-9. Nachgiebigkeit stimmt bei 1e-8 mit AMG auf 1e-13 überein, bei 1e-4 auf 5e-7 (Zustand)
  bzw. 1e-5 (Adjungierte).
- **Speicher:** Hierarchie ohne Feinmatrix 255 MB gegen 612 MB bei AMG; Spitze des Aufbaus (tracemalloc)
  576 MB gegen 2.989 MB.
- Bei 1e-8 kalt braucht Multigrid weniger Schritte als AMG (spät 59 gegen 83), jeder Schritt kostet etwa
  die Hälfte. Die Adjungierte braucht spät mit Warmstart nur 1 bis 2 Schritte; der Zustand bestimmt die Lösezeit.

### Bewertung gegen die vorab festgelegte Abnahme

1. Zeit höchstens die Hälfte der AMG-Zeit in allen drei Zuständen: **erfüllt** von allen drei
   Galerkin-Varianten; Tschebyschow 3: 20 %, 32 %, 35 %.
2. Spätphase nicht mehr CG-Schritte als AMG (AMG 21): nur **Tschebyschow 3 (18)** erfüllt das streng;
   Tschebyschow 2 (22) und Jacobi 2 (26) liegen darüber, aber im Band 14 bis 30.
3. Residuum unter Toleranz: **erfüllt**, gegen die echte Matrix nachgeprüft.

Verwendbare Variante für Stufe 2: **Galerkin (elementweise) + Tschebyschow Grad 3**. Tschebyschow 2 ist
etwas schneller (spät 12,4 s gegen 13,9 s), braucht aber mehr Schritte.

### Angenommen oder nicht gemessen

- **Der Gewinn je Iteration ist hochgerechnet, nicht gemessen:** rund 25 bis 40 s von rund 60 s. Das folgt
  aus den Löserzeiten dieser Tabelle; ob der Optimierungspfad bei 1e-4-Lösungen mit Multigrid dasselbe
  Ergebnis liefert, ist Gegenstand von Stufe 3.
- **Nicht gemessen:** Verhalten direkt nach β- und p-Sprüngen (Iteration 150 liegt nicht an einem Sprung),
  mehrere Lastfälle, ein Halten der Hierarchie (entfällt vermutlich, da der Aufbau 3 s kostet), Zustände
  mit anderen Bauteilen und schmaleren Strukturen als dem Beispielbauteil. Ein Bauteil, drei Zustände.
- Die Quelle sagt nichts zu ungeraden Maßen; dass das Aufrunden mit abgeschnittenem Rand trägt, ist hier
  an einem Gitter und drei kleinen Testgittern gezeigt, nicht allgemein.

### Auffälligkeiten

- Der erste Mitschnitt enthielt auch die Lösungen der Schlussauswertung nach dem MMA-Schritt
  (`schleife.py`, andere Matrix); der Mitschnitt wurde auf den ersten Löser beschränkt und alles neu gemessen.
- Der frisch erzeugte Lauf ist bitgleich mit dem Originallauf (c in Iteration 59 gleich).

### Durchsicht (Stufe 1)

1. **Analyse.** Aus Annahme (Faktor 2 aus der Matrix-Vektor-Zeit) wurde Messung auf der Löserebene
   (Faktor 3 bis 5 beim Löser, 20 bis 35 % der AMG-Zeit). Offen bleibt der Faktor auf die ganze Iteration
   und der Optimierungspfad. Der Plan hatte „Neudiskretisierung oder Galerkin" als offene Frage; sie ist
   zugunsten von Galerkin beantwortet.
2. **Aufräumen.** Der Spike behält die Neudiskretisierung als Gegenprobe; der Plan (Abschnitt 3) ist an
   dieser Stelle überholt und wird bei Stufe 2 angepasst.
3. **Optimierung.** Nicht Gegenstand (Messung des Prototyps).
4. **Richtigkeit.** `ruff check` und `ruff format --check` am Spike sauber; kein Produktcode, daher
   `python -m pytest` nicht neu gelaufen.

### Entscheidung, die ansteht

Stufe 2 (Einbau hinter `LinearSolver`, Tests zuerst, Rückfall auf AMG bei Schrittdeckel) ist **nicht
begonnen** und braucht die Freigabe. Danach folgt Stufe 3 (voller 1-mm-Lauf gegen den frischen Lauf, Abnahme
70 % Laufzeit, c auf 0,1 %); der Standard wird erst nach Stufe 3 und mit Zustimmung umgestellt.

## Geometrischer Multigrid, Stufe 2: Einbau, Standard bleibt AMG (02.11.2026)

Plan: `docs/plan_multigrid.md`. Stufe 2 war freigegeben, Stufe 3 (voller Lauf) und das Umstellen des
Standards sind es nicht.

### Was geändert wurde

- **Neu:** `src/strukturoptimierer/fem/mehrgitter.py` (Stufenbau mit Aufrunden und abgeschnittenem Rand,
  trilineare Prolongation, festes Nichtnullmuster je Stufe, **elementweises Galerkin**, Lanczos mit
  Keim `LOESER_KEIM`, Tschebyschow Grad 3, V-Zyklus, `pcg`, `MehrgitterLoeser` mit Rückfall auf AMG) und
  `tests/test_mehrgitter.py` (50 Tests, Punkte (a) bis (h) des Plans).
- **Geändert:** `fem/loeser.py` (`VERFAHREN` um `"mehrgitter"`, `waehle_loeser(..., mehrgitter=(struktur,
  skalierung))`), `fem/operator.py` (`faktorisieren(..., skalierung=None)`, `mehrgitterstruktur()` einmal
  je Operator), Durchreichen der Skalierung in `optimize/funktionale.py`, `strength/sensitivitaet.py`,
  `optimize/nachrechnung.py`, `optimize/planer.py`; `fem/__init__.py` exportiert `MehrgitterLoeser`;
  `hierarchie_halten=True` zusammen mit `"mehrgitter"` ergibt eine deutsche Fehlermeldung.
- **Auswahl:** Die Löserwahl steht nirgends in der YAML-Konfiguration, sondern läuft über das Argument
  `verfahren`. Der Wert `"mehrgitter"` kam deshalb in die vorhandene, geprüfte Werteliste.
  `"automatisch"` bleibt unverändert (direkt unter 12.000 Freiheitsgraden, darüber AMG). Einen YAML-Schlüssel
  gibt es **nicht**; falls Stufe 3 oder das Produkt einen braucht, ist das eine eigene Entscheidung.
- **Spike** `spikes/mg_prototyp.py`: nur der Kopf geändert, er ist als historischer Messstand gekennzeichnet
  und verweist auf `fem/mehrgitter.py` als gültige Herleitung. Er importiert den Produktcode nicht, damit
  seine Zahlen nachrechenbar bleiben; eine zweite Fassung der Herleitung bleibt also bestehen, gekennzeichnet
  (Lektion 27; bei der Durchsicht in Stufe 4 entscheiden).
- `docs/plan_multigrid.md`: Stand und Abschnitt 3 auf den Befund gebracht, Abnahme von Stufe 3 unverändert.

### Konstanten (je mit Begründung im Code)

| Konstante | Wert | Herkunft |
|---|---|---|
| `GROBSTE_NDOF` | 5000 | aus dem Spike; vier Stufen bei 1 mm, gröbste mit 3.465 Freiheitsgraden |
| `TSCHEBYSCHOW_GRAD` | 3 | gemessen (Stufe 1) |
| `TSCHEBYSCHOW_UNTEN` | 1/30 | üblicher Wert (pyamg-Vorgabe), **nicht abgestimmt** |
| `LANCZOS_SCHRITTE`, `LAMBDA_ZUSCHLAG` | 12, 1,1 | aus dem Spike, nicht einzeln abgestimmt |
| `MEHRGITTER_DECKEL` | 180 | 3 × die höchste gemessene Schrittzahl (59), nur hergeleitet, an keinem Fehlschlag gemessen |

Der Rückfall auf AMG greift bei Deckel, indefinitem oder nicht endlichem Vorkonditionierer, zu großem echtem
Residuum oder singulärer gröbster Stufe; danach bleibt dieser Löser bei AMG. Scheitert auch AMG, kommt dessen
deutsche `RuntimeError`.

### Gemessen: Produkt gegen Spike (Spätzustand `amg_150_frisch`, Iteration 150, 1 mm)

| | Produkt (3 Läufe) | Spike (gleicher Prozess) |
|---|---|---|
| Aufbau | 2,78 / 2,83 / 2,79 s | 2,80 s |
| Aufbau + Lösen, 1e-4 warm | 14,27 / 14,94 / 14,31 s | 14,03 s |
| CG-Schritte Zustand/Adjungierte | 18/2 | 18/2 |
| CG-Schritte 1e-8 kalt | 59/40 | 59/40 |

Matrizen bitgleich zum Spike (Abweichung 0,0), einmalige Struktur 1,98 s. Eine echte Iteration über den
Produktpfad mit `verfahren="mehrgitter"` lief ohne Rückfall (Residuen 8,3e-5 und 5,2e-5); sie dauerte 79,0 s
einschließlich einmaligem Strukturaufbau, Kette, Brücke und Schlussauswertung. **Das ist kein Vergleich mit
AMG;** der gehört zu Stufe 3.

### Tests

- Neue Tests: 50 (`tests/test_mehrgitter.py`). Der Subagent meldet `python -m pytest`: 2471 bestanden,
  0 rot, 506 s. Von mir nachgeprüft: `tests/test_mehrgitter.py` und `tests/test_hierarchie_halten.py`
  (77 bestanden), `ruff check .` und `ruff format --check .` sauber. Die Gesamtsuite habe ich nicht
  selbst wiederholt.
- Im Pytest-Log steht am Ende `RuntimeError: Internal C++ object (PySide6.QtGui.QOffscreenSurface) already
  deleted`: Lärm beim Abbau eines Qt-Tests, Exit-Code 0.
- Gemessen: Galerkin == PᵀKP auf allen Stufen (< 1e-13); Lösung gegen den direkten Löser auf ungeraden
  Gittern mit Hohlräumen, Teilflächenlager und einzeln gesperrten Richtungen; flache und kleine Gitter
  (40×1×1 braucht 71 Schritte ohne Rückfall; 1×1×1, 2×1×1, 1×1×7 u. a.); Bitgleichheit, globaler Zufall
  unberührt; Richtungs-Gradiententest (Nachgiebigkeit und Festigkeit) auf 17×9×9 mit echter Grobstufe.

### Gefundener Fehler

Die erste Fassung von `elementfreiheitsgrade` rechnete mit dem int8 von `LOKALE_KNOTEN` und lief bei 1 mm
in negative Indizes; die kleinen Testgitter zeigten das nicht. Behoben, der Regressionstest (60×3×2) war
vorher rot. Lehre: Indexüberläufe zeigen sich erst bei realer Größe, deshalb die Produktmessung auf 1 mm.

### Angenommen oder offen

- Der Deckelwert 180 und die Annahme, dass Rückfälle im vollen Lauf selten sind (nicht gemessen; Stufe 3).
- Ein Bauteil, ein Zustand für die Zeitmessung; nach β- und p-Sprüngen nicht gemessen.
- **Singuläre gröbste Stufe:** möglich bei bestimmten Lagermustern am abgeschnittenen Rand (abhängige Spalten
  von P), **nicht nachgewiesen**; abgedeckt nur durch den Rückfall, der Test ersetzt dafür `splu`.
- **Rückfälle werden nicht protokolliert:** `rueckfaelle`, `rueckfallgrund`, `verfahren_zuletzt` stehen nur am
  Löser. **Vor Stufe 3 ins Verlaufsprotokoll nehmen**, sonst ist nicht sichtbar, wie oft der Rückfall greift.
- Dass k aus derselben Skalierung stammt wie die Struktur, wird nicht geprüft; eine Abweichung verschlechtert den
  Vorkonditionierer, macht die Lösung aber nicht falsch (Residuum wird gegen k nachgeprüft).
- `speicher_bytes` zählt die geteilte Struktur mit (allein `Muster.platz` auf Stufe 1 rund 194 MB als int64);
  int32 würde das halbieren, nicht gemessen und nicht geändert.
- Der Tetraederpfad ist nicht betroffen und unterstützt `"mehrgitter"` nicht.

### Durchsicht (Stufe 2)

1. **Analyse.** Aus dem Prototyp wurde Produktcode, der die Spike-Zahlen reproduziert (Matrizen bitgleich).
   Neu gemessen ist die Gleichheit von Produkt und Spike; Stufe-3-Fragen (Laufzeit, Ergebnisgleichheit, Rückfallrate)
   bleiben Annahme.
2. **Aufräumen.** Spike gekennzeichnet statt gelöscht; Plan aktualisiert. Entscheidung über den Spike in Stufe 4.
3. **Optimierung.** Nicht Gegenstand; Zeitvergleich mit AMG folgt in Stufe 3.
4. **Richtigkeit.** pytest grün (laut Subagent gesamt, von mir 77 Tests nachgeprüft), Ruff sauber.
   Nicht von den Tests abgedeckt: reale Läufe mit Rückfall, β-Sprünge, andere Bauteile.

### Entscheidung, die ansteht

Stufe 3 (voller 1-mm-Lauf mit `verfahren="mehrgitter"` gegen den frischen Lauf vom 01.11.: Laufzeit höchstens 70 %,
c auf 0,1 %, Nachweis im Rahmen der Streuung, binär andere Zellen unter 1 %) braucht die Freigabe. Vorher kommen die
Rückfälle ins Verlaufsprotokoll.

## Geometrischer Multigrid, Stufe 3: voller 1-mm-Lauf, Auslastung verfehlt das Kriterium (02.11.2026)

Plan: `docs/plan_multigrid.md`. Gelaufen ist derselbe Lauf wie am 01.11. (gleiche `konfig.yaml` und STEP,
Hash geprüft), aber mit `verfahren="mehrgitter"`; der Produktstandard ist unverändert AMG. Skript:
`spikes/mehrgitter_lauf.py` (patcht nur im Prozess; die Einzellösungen außerhalb der Schleife, Vorher/Nachher
und Festigkeitsprüfung, rechnen weiter mit AMG und liegen außerhalb der gemessenen Zeit).

### Teil 1: Löserangaben im Verlaufsprotokoll

Neu im Protokoll je Iteration: `verfahren`, `cg_zustand`, `cg_adjungiert` (je Lastfall; beim direkten Löser
`null`), `rueckfaelle_zustand`, `rueckfaelle_adjungiert`, `rueckfallgrund` und die Summen
`rueckfaelle_zustand_bisher`, `rueckfaelle_adjungiert_bisher`. Umsetzung: `Loesungsbericht` und `Mitschrift`
(Hülle um den Löser, ändert die Rechnung nicht) in `fem/loeser.py`; `optimize/schleife.py`,
`funktionale.py`, `tetfunktionale.py`, `lauf.py`, `projekt.py`. Der Checkpoint trägt `rueckfaelle_bisher`;
ein älterer Checkpoint ergibt `null` (unbekannt) statt stilles Neuzählen ab 0. In `stufen.py` und
`nachrechnung.py` (Fortsetzungen im selben Prozess) stehen die Summen ab dort als `null`.
Tests zuerst (`tests/test_loeserprotokoll.py`, 25 Fälle; `tests/test_cli.py` geprüft auf Weiterzählen);
Subagent meldet `python -m pytest` 2493 bestanden, 518 s. Von mir nachgeprüft: 113 Tests aus diesen drei
Dateien bestanden, Ruff sauber; die Gesamtsuite habe ich nicht wiederholt.

### Gemessen: Abnahme von Stufe 3, Zahl für Zahl

| Kriterium | Vergleich AMG (01.11.) | Mehrgitter (02.11.) | Abweichung | Grenze | Urteil |
|---|---:|---:|---:|---|---|
| Laufzeit Optimierung | 10.836 s (180,6 min) | 5.376 s (89,6 min) | **49,6 %** | ≤ 70 % | erfüllt |
| Summe der Iterationszeiten | 10.759 s | 5.327 s | 49,5 % | – | stützt die Zeile darüber |
| c im Voxelmodell | 8,7961 | 8,7931 | −0,034 % | ±0,1 % | erfüllt |
| Nachweis fTetWild: Nachgiebigkeit | 9,034 | 9,028 | −0,066 % | ±0,16 % | erfüllt |
| Nachweis fTetWild: Auslastung | 0,05642 | 0,05514 | **−2,27 %** | ±0,9 % | **nicht erfüllt** |
| binär andere Zellen (Schwelle 0,5) | – | 1.306 von 318.087 | 0,41 % | < 1 % | erfüllt |

Gleiche Urteile wie im Vergleichslauf: Rückgabe 2 („beanstandet"), Brücke 1 Stelle, Mindestdicke 0,72 %
gegen 0,71 %. Grauanteil 3,65 % gegen 3,76 %. Die c-Werte stimmen bis Iteration 2 auf allen gedruckten
Stellen überein.

**Zur Auslastung (nicht umgedeutet):** Das Kriterium ±0,9 % stammt von **einem** Entwurf mit
nichtdeterministischem fTetWild. Hier sind Entwurf (0,41 % der Zellen anders) und Netz (208.816 gegen
196.234 Tetraeder) verschieden; **ob die −2,27 % vom Entwurf oder von der Netzstreuung kommen, ist nicht
getrennt.** Einordnung, die gemessen ist: Alle bisherigen fTetWild-Werte dieses Bauteils liegen zwischen
0,0551 und 0,0564 (drei Läufe 01.11.: 0,0552 / 0,0554 / 0,0557, ohne Vergröberung 0,0562; AMG-Lauf 0,0564;
dieser Lauf 0,0551; die gehaltene Hierarchie lag am 02.11. ebenfalls −2,8 % unter dem AMG-Lauf), die CalculiX-Netzreihe vom 02.11. gibt 0,0554 bis 0,0565.
Der AMG-Vergleichswert 0,0564 liegt also am oberen, der Wert dieses Laufs am unteren Rand desselben
Bandes. Im Voxelmodell ist die Auslastung 0,04712 gegen 0,0472 und die Festigkeitsprüfung in beiden Läufen
0,047.

### Gemessen: Rückfälle und CG-Schritte

- **Rückfälle: 0 von 150 Iterationen** (Zustand und Adjungierte, 302 Lösungen alle mit Mehrgitter; von mir
  im Protokoll nachgezählt: Summe 0). Die gröbste Stufe war nie singulär. Echte Residuen höchstens 9,99e-5,
  Median 7,7e-5, bei Toleranz 1e-4. Der Deckel 180 wurde nie berührt (Höchstwert 27); **er bleibt damit
  ungeprüft** (an keinem Fehlschlag gemessen).
- CG-Schritte im Mittel (Zustand / Adjungierte): Iteration 0–9: 6,1 / 3,7; 10–39: 12,2 / 6,8; 40–74: 14,9 / 8,1;
  75–99: 18,9 / 11,0; 100–124: 21,2 / 12,6; 125–149: 16,6 / 2,6; ganzer Lauf 15,8 / 7,9. Ein Vergleich mit dem
  AMG-Lauf aus dessen Protokoll ist **nicht möglich** (das Feld gab es nicht); Anhalt aus dem Profil vom
  01.11.: AMG Zustand 17,8 (früh) bis 21,7 (spät, 14 bis 30), Mehrgitter liegt in derselben Größenordnung.

### Gemessen: Zeit je Iteration (Mittel in s)

| Iteration | AMG gesamt | Mehrgitter gesamt | Aufbau | Lösen Zustand | Lösen Adjungierte | Rest |
|---|---:|---:|---:|---:|---:|---:|
| 0–9 | 60,1 | 24,4 | 2,93 | 3,78 | 2,30 | 15,4 |
| 10–39 | 69,8 | 31,0 | 2,98 | 7,40 | 4,18 | 16,4 |
| 40–74 | 70,0 | 32,6 | 2,83 | 8,60 | 4,70 | 16,5 |
| 75–99 | 81,1 | 38,2 | 2,95 | 11,60 | 6,84 | 16,9 |
| 100–124 | 84,3 | 44,5 | 3,24 | 14,86 | 8,28 | 18,1 |
| 125–149 | 59,1 | 37,8 | 3,58 | 13,08 | 2,23 | 18,9 |

Längste Iteration 54,7 s gegen 123,5 s (AMG). Der Löser (Aufbau 3,08 s plus Lösen) macht 2.758 s aus, 51,8 %
der Iterationszeit (AMG laut Profil rund 70 %). Der **Rest** (Brücke, Kette, MMA, FE-Aufbau) beträgt im Mittel
17,1 s je Iteration und wächst von 15,4 auf 18,9 s; **die Ursache des Wachstums ist nicht untersucht.**
Der Rest ist jetzt knapp die Hälfte der Iteration; der nächste Hebel liegt dort (Brücken-Rückwärtsweg,
9,4 s im Profil vom 01.11.).

**Speicher:** Spitze des Arbeitssatzes 14,17 GB nach der ersten Iteration, 14,44 GB am Ende der Optimierung,
19,05 GB mit Nachbearbeitung und Nachweis. Für den AMG-Lauf liegt keine Spitze vor, also **kein Vergleich**.

### Interpreter

Der Lauf lief mit der PARDISO-Umgebung (`so_pardiso_venv`), nicht mit `so` wie im Auftrag, weil der
Vergleichslauf laut Arbeitsstand ebenfalls dort rechnete und der Nachweis mit 0,9 Mio. Freiheitsgraden in `so`
über SuperLU liefe. Die Optimierung selbst nutzt weder PARDISO noch numba; Unterschied ist numpy 2.5.4 gegen
2.5.3. Rechnerlast vor dem Start: nur zwei untätige uvicorn-Server eines anderen Projekts, kein ccx, kein
anderer Lauf.

### Bewertung und Vorbehalte

- **Vorbehalt Zeit:** je ein Lauf pro Variante, Rechnerlast nicht kontrolliert. Die bekannte Streuung frischer
  AMG-Läufe beträgt 12.505 s (29.10.) gegen 10.836 s (01.11.), 13 %, unaufgeklärt. Mit 13 % Zuschlag läge das
  Mehrgitter bei höchstens etwa 56 % und damit weit unter 70 %.
- **Nach dem vorab festgelegten Maßstab sind 4 von 5 Werten erfüllt; die Auslastung ist verfehlt.** Das Kriterium
  wurde nicht nachträglich geändert.
- Offen: ob die −2,27 % vom Entwurf oder vom Netz kommen. Eine Messung, die das trennt (der Nachweis mehrfach
  auf jedem der beiden Dichtefelder, fTetWild ist nichtdeterministisch), ist nicht gemacht.
- Angenommen: ein Bauteil, ein Lauf; Deckel 180 ungeprüft; Wachstum des Rests unerklärt.

### Durchsicht (Stufe 3)

1. **Analyse.** Aus der Hochrechnung „Faktor 2" ist eine Messung geworden: 49,6 % der Laufzeit, c auf 0,034 %,
   keine Rückfälle. Offen bleibt allein die Auslastung (Streuung des Nachweises). Frühere Befunde, die auf
   Iterationszeiten des AMG-Laufs beruhen (Profil 01.11.: „AMG 70 %"), gelten nur für AMG; der Plan-Überschlag
   „Faktor etwa 2" ist bestätigt (gemessen 2,0 über den Lauf).
2. **Aufräumen.** `spikes/mehrgitter_lauf.py` (neu, Messlauf) und `spikes/halten_lauf.py` sind verwandt; die
   Entscheidung über beide fällt in Stufe 4 zusammen mit `hierarchie_halten` und dem Spike `mg_prototyp.py`.
3. **Optimierung.** Nicht Gegenstand; der gemessene Rest von 17 s je Iteration ist der nächste Kandidat.
4. **Richtigkeit.** pytest grün (laut Subagent gesamt, von mir 113 Tests nachgeprüft), Ruff sauber.

### Entscheidung, die ansteht

Standard auf „mehrgitter" umstellen (Änderung der M0-Entscheidung, nur mit Zustimmung des Nutzers) und vorher
die Auslastung klären: Entwurf oder Netz.

## Streuung des Nachweises und Restprofil des Mehrgitters (02.11.2026)

Anlass: Stufe 3 hatte die Auslastung verfehlt (−2,27 % bei ±0,9 %), und der „Rest" je Iteration wuchs im
Mehrgitter-Lauf von 15 auf 19 s. Skripte: `spikes/nachweis_streuung.py` und `spikes/rest_profil.py`
(Interpreter `so_pardiso_venv`). Produktcode unverändert. Rohdaten im Scratchpad gehen verloren; die
Zahlen stehen hier.

### A: Netzstreuung gegen Entwurfseffekt

Weg des Produktlaufs (`baue_aufgabe`, `fertiges_netz` aus `dichtefeld.npz`, `nachweis_am_netz`, Kante 2 mm,
PARDISO, gleiche Lagerregel und Vorschrift). 4 frische Nachweise je Entwurf, nacheinander, abwechselnd.

| Entwurf | Auslastung (4 Werte) | Mittel | Min–Max | Std rel. | c Mittel ± Std |
|---|---|---:|---|---:|---|
| AMG-Lauf (01.11.) | 0,05586 / 0,05479 / 0,05515 / 0,05510 | 0,05522 | 0,05479–0,05586 | 0,82 % | 9,0301 ± 0,0020 |
| Mehrgitter-Lauf (02.11.) | 0,05568 / 0,05556 / 0,05536 / 0,05503 | 0,05541 | 0,05503–0,05568 | 0,51 % | 9,0277 ± 0,0062 |

- **Gemessen, Kette deterministisch:** das neu gebaute STL ist in allen 8 Läufen SHA-256-gleich mit dem
  `ergebnis.stl` des jeweiligen Laufs, die Vergröberung je Entwurf gleich. Die Streuung entsteht allein in
  fTetWild.
- **Urteil nach der vorab festgelegten Regel:** Die Bereiche überlappen (der MG-Bereich liegt ganz im AMG-Bereich),
  die Differenz ist **mit Netzstreuung vereinbar**. Die Mittel liegen 0,00018 auseinander (MG +0,33 %), weniger als
  die größere einfache Standardabweichung (0,00045). Nur zur Einordnung: Welch-t p = 0,52, Mann-Whitney p = 0,69.
- **Grenzen:** n = 4 je Entwurf (Standardabweichung nur auf Faktor 0,6 bis 3,7 genau); Unterschiede unter etwa
  1 % sind so weder nachweisbar noch auszuschließen; ein Bauteil, eine Kante.
- **Offen:** Der Lauf-Wert des AMG-Entwurfs (0,05642 aus dem Produktlauf) liegt über allen 4 frischen AMG-Werten
  (2,7 Standardabweichungen über deren Mittel). Ob das ein seltener Ausreißer ist oder die Streuung breiter als
  n = 4 zeigt, ist nicht geklärt. Alle 10 Werte zusammen liegen zwischen 0,05479 und 0,05642 (etwa 3 %).
- **Folgerung:** Das Kriterium „±0,9 % an einem einzelnen Nachweis" aus Stufe 3 war **zu eng**: schon innerhalb
  eines Entwurfs streuen Einzelwerte über 1,9 %. Die Stufe-3-Auslastungszeile bleibt formal „verfehlt" (das
  Kriterium wurde nicht nachträglich geändert), ist aber **erklärt**; für künftige Vergleiche gilt der Vergleich
  von Mittelwerten mehrerer Nachweise oder ein Band (Vorschlag, nicht festgelegt).
- Die Nachgiebigkeit streut viel weniger (Std 0,02 bis 0,07 %). Dauer je Nachweis 570 bis 753 s, Arbeitssatz 16,3
  bis 19,0 GB.
- **Auffällig:** Das Maximum der Auslastung liegt in allen 8 Läufen **am Rand der Ausnahmezone eines Lagers**
  (5-mal Lager 1, 3-mal Lager 2; Abstand zur Lagerachse 5,51 bis 5,78 mm, also 0,01 bis 0,28 mm außerhalb von
  Lagerradius 2,5 mm + Zone 3 mm). Die Lage entlang der Achse springt von Netz zu Netz. Die Auslastung misst damit
  vor allem, welches Tetraeder gerade noch außerhalb der Zone liegt (Vermutung, nicht gemessen; angenommen ist,
  dass die Zone vom Zylindermantel aus gemessen wird). **Das betrifft die Aussagekraft der Kennzahl, nicht nur
  ihre Streuung** und gehört zur Eichung der Vorschrift (Punkt 6 der Liste).

### B: Der Rest einer Mehrgitter-Iteration (Mittel zweier Messungen, s)

Messweise von `iteration_profil.py` mit `verfahren="mehrgitter"` (nur im Prozess), je Zustand ein Prozess mit 7
Iterationen, erste verworfen, n = 6. Früh und Mitte stammen aus der **AMG-Trajektorie**, der späte Zustand ist
Iteration 150 des Mehrgitter-Laufs (ein Checkpoint bei 140 existiert nicht).

| Posten | früh (p 1, β 1) | Mitte (p 3, β 4) | spät (p 3, β 16) |
|---|---:|---:|---:|
| Kette vorwärts (davon Brücke) | 2,13 (2,02) | 1,99 (1,88) | 1,97 (1,87) |
| FE-Aufbau | 1,10 | 1,14 | 1,11 |
| Mehrgitter-Aufbau (Galerkin / Lanczos) | 2,74 (1,45 / 1,04) | 2,73 | 2,74 |
| Lösen Zustand (CG-Schritte) | 3,44 (6) | 7,42 (13,2) | 8,32 (14,7) |
| Lösen Adjungierte (CG-Schritte) | 1,88 (3,2) | 2,97 (5,2) | 1,24 (2,0) |
| Kette rückwärts (davon Brücke) | 9,54 (9,33) | 9,56 (9,34) | 9,64 (9,43) |
| MMA | 1,47 | 2,81 | 1,79 |
| Festigkeit ohne Lösen | 0,39 | 0,39 | 0,39 |
| Nachgiebigkeit + Ableitung, gc, Protokoll | je < 0,1 | | |
| **Iteration ungestört** | 22,76 | 29,22 | 27,11 |
| **Rest** (Iteration − Aufbau − Lösen) | 14,6 / 14,8 | 15,9 / 16,0 | 14,8 / 15,1 |

- **Die Brücke rückwärts mit 9,3 bis 9,4 s ist der größte Einzelposten** und in allen Zuständen gleich;
  `_normierter_anteil` wird in allen drei Zuständen exakt 9.918-mal je Iteration aufgerufen, die Kandidatenzahl
  hängt nicht vom Entwurf ab. Subnormale Zahlen spielen keine Rolle (0 von 665 Mio. Werten; mit DAZ/FTZ gleiche
  Zeit). Speicherbereinigung unter 0,05 s, Speicherdruck kein Faktor (9 bis 13 GB frei).
- **Die Mitte ist um etwa 1,2 s teurer wegen der MMA** (subsolv 2,75 s statt 1,4 bis 1,7 s); das erklärt den
  Anstieg zwischen Iteration 0–9 und 40–74.
- **Das Wachstum des Rests auf 18,9 s im Lauf ist kein Merkmal des späten Entwurfs:** bei ruhigem Rechner kostet
  der späte Zustand 14,8 bis 15,1 s. Im Lauf sprang die Zeit **ab Iteration 111 plötzlich** bei unverändertem p
  und β, und **auch die Löserposten wurden teurer** (Aufbau 2,90 → 3,55 s, +23 %; Kosten je CG-Schritt 0,60 →
  0,79 s, +32 %; Rest 16,2 → 19,0 s, +18 %). Das passt zu einer Ursache außerhalb der Rechnung. **Was es war, ist
  nicht geklärt;** für die Laufzeit gibt es keine Lastdaten.
- Folge für Stufe 3: Der Zeitvergleich 49,6 % ist damit eher **pessimistisch** für das Mehrgitter, wenn der Sprung
  ab 111 externe Last war (nicht belegt). Der frühere Satz „der Rest wächst von 15 auf 19 s" ist hiermit
  eingeschränkt.
- Auffällig: Seitenfehler 3,7 bis 5,8 Mio. je Iteration (15 bis 24 GB neu eingeblendeter Speicher, wächst mit den
  CG-Schritten); die Zeitkosten sind nicht gemessen.
- Falle im Werkzeug: In der Tabelle von `iteration_profil.py` enthält „Rest der Auswertung" beim Mehrgitter
  fälschlich den Mehrgitter-Aufbau (2,74 s), weil nur „AMG Aufbau" abgezogen wird. Hier korrigiert; der Spike selbst
  ist nicht geändert.

### Hebel für den Rest (alle Gewinne Schätzungen, nichts umgesetzt)

| Posten | Zeit | Hebel | Schätzung | Haken |
|---|---:|---|---|---|
| Brücke rückwärts | 9,3 s | Gewichte je Verschiebung zusammenfassen (Σ_k shift_v(nt·W_k) = shift_v(nt·ΣW_k)) und über alle Schichten vorweg bündeln; bleibt je Schicht und Adjungierter bei ~160 Verschiebe-Additionen; Zwischenspeicher gut 400 MB | 9,3 → 2 bis 4 s, also 5 bis 7 s je Iteration (20 bis 25 %) | nicht bitgleich (andere Summationsreihenfolge); Bitgleichheit ist im Code ausdrücklich gefordert → Entscheidung des Nutzers; Gradiententest Pflicht |
| Mehrgitter-Aufbau | 2,7 s | Lanczos (1,03 s): λ_max der Vorgängeriteration als Start oder weniger Schritte; Galerkin (1,45 s): Puffer wiederverwenden | −0,5 bis −0,8 s und −0,3 bis −0,5 s | zu kleines λ_max macht Tschebyschow instabil, braucht Prüfung |
| Brücke vorwärts | 1,9 s | Paare einer Richtung als 2D-Feld bündeln | 1,9 → 0,7 bis 1,0 s | auch nicht bitgleich; Reihenfolge ist bewusst festgelegt |
| MMA | 1,5 bis 2,8 s | innere Iterationen messen (nicht gemessen), Warmstart der dualen Variablen | höchstens −1 s, unsicher | Fremdcode (pyMOTO subsolv) |
| FE-Aufbau | 1,1 s | schablonenweise über Verschiebungen des s-Gitters oder Zwischenfeld (1,5 GB) wiederverwenden | −0,4 bis −0,7 s | |

Zusammen grob 7 bis 10 s von etwa 15 s Rest (Schätzung).

### Durchsicht

1. **Analyse.** Aus „Auslastung verfehlt, Ursache offen" ist „mit Netzstreuung vereinbar, Kriterium zu eng" geworden
   (gemessen, n = 4). Der Befund „Rest wächst" gilt nicht unbesehen: er kam zum größten Teil von einer Verlangsamung
   ab Iteration 111 (Ursache offen). Die Auslastung als Kennzahl hängt an der Zonengrenze (Vermutung).
2. **Aufräumen.** Zwei neue Spikes (Ruff sauber); `rest_profil.py` und `iteration_profil.py` überschneiden sich in
   der Messweise, Entscheidung in Stufe 4 mit den übrigen Spikes.
3. **Optimierung.** Nichts geändert; die Hebel sind Schätzungen.
4. **Richtigkeit.** Kein Produktcode, daher kein pytest; Ruff an den Spikes sauber.

### Entscheidungen, die anstehen

- Standard auf `"mehrgitter"` umstellen (Änderung der M0-Entscheidung): Stufe 3 erfüllt Laufzeit, c, Nachweis-c und
  binäre Zellen, die Auslastung ist erklärt.
- Brücken-Rückwärtsweg: Bitgleichheit aufgeben für 20 bis 25 % je Iteration?
- Iterationszahl (letzte 40 Iterationen bringen 0,17 % in c).

## Standard auf Mehrgitter umgestellt (03.11.2026)

Freigegeben vom Nutzer: Der Standard der Zustands- und Adjungierten-Lösung auf dem Voxelgitter wechselt von
AMG zum geometrischen Mehrgitter (`fem/mehrgitter.py`, Rückfall auf AMG). Das ändert die M0-Entscheidung.
Begründung: Stufe 3 (49,6 % Laufzeit, c −0,034 %, 0 Rückfälle in 302 Lösungen) und die Streuungsmessung
(Auslastung mit Netzstreuung vereinbar).

### Regel

`verfahren="automatisch"`: unter `GRENZE_DIREKT_NDOF` (12.000) direkt; darüber Mehrgitter, **wenn der
Aufrufer die Skalierung mitgibt** (`FEOperator.faktorisieren(k, skalierung=s)` baut dann die
Mehrgitterstruktur einmal je Operator), sonst AMG. `verfahren="amg"` erzwingt AMG wie bisher.
`hierarchie_halten=True` zusammen mit dem Mehrgitter (ausdrücklich oder als Standard oberhalb der Grenze)
ergibt eine deutsche Fehlermeldung, die `verfahren='amg'` nennt; keine stille Umschaltung.

### Was geändert wurde

- `fem/loeser.py`: `waehle_loeser` ("automatisch" + `mehrgitter` → Mehrgitter), Kommentar bei `VERFAHREN`
  (M0-Entscheidung), Modul-Docstring, Hinweis [A] bei `GRENZE_DIREKT_NDOF`.
- `fem/operator.py`: `faktorisieren` reicht bei "automatisch" mit Skalierung oberhalb der Grenze die Struktur durch.
- `optimize/funktionale.py`: Prüfung `hierarchie_halten` gegen Mehrgitter-Standard.
- Docstrings: `fem/mehrgitter.py`, `optimize/lauf.py` (`hierarchie_halten`, `verfahren`); `docs/plan_multigrid.md` (Stand).

### Aufrufer (alt → neu, oberhalb der Grenze)

| Aufrufer | Skalierung geliefert | alt | neu |
|---|---|---|---|
| Optimierungsschleife `Funktionale._zustand` (über `fuehre_lauf_aus`: `projekt.py`, `stufen.py`, Nachrechnung `baue_laeufer`) | ja | AMG | Mehrgitter |
| Adjungierte der Festigkeit in der Schleife (teilt den Löser des Zustands) | – | AMG | Mehrgitter |
| `strength/sensitivitaet.py` ohne mitgegebenen Löser | ja | AMG | Mehrgitter |
| `nachgiebigkeit_und_ableitung`, `FEOperator.loese` | ja | AMG | Mehrgitter |
| über `loese`: Festigkeitsprüfung (`pruefung.py`), Nachweis am Voxelmodell (`validation/nachweis.py`), Orientierung/Kurzrechnung (`orientation.py`) | ja | AMG | Mehrgitter |
| `nachrechnung.py` (`nachgiebigkeit_vollstaendig_gefuellt`), `planer.py` | ja | AMG | Mehrgitter |
| `faktorisieren(k)` ohne Skalierung | nein | AMG | AMG |
| Tetraederpfad (`TetFunktionale`, eigener AMG-Vorkonditionierer; `loese_tetraeder` PARDISO/SuperLU) | – | AMG / direkt | unverändert |
| `hierarchie_halten=True` ohne Verfahren | – | AMG gehalten | **Fehler**, `verfahren='amg'` nötig |

### Gemessen

- Tests zuerst, rot beobachtet: 4 der neuen Tests schlugen vor der Änderung fehl (Wahl mit Struktur,
  Operator mit Skalierung, Fehler bei `hierarchie_halten`, Verlaufsprotokoll), die Schutztests (AMG
  erzwingbar, ohne Struktur AMG, unter der Grenze direkt, Tetraederpfad) waren schon grün.
- `python -m pytest`: 2505 bestanden, 509,9 s (Exit 0; ein erster Gesamtlauf davor ebenfalls Exit 0, 526 s). `ruff check .` und `ruff format --check .` sauber.
- Kurzer Lauf über den Produktpfad ohne Löserangabe: `strukturoptimierer rechne examples/test1_kragarm.yaml
  --iterationen 4 --kein-nachweis --keine-nachrechnung` (2 mm, 46.800 Elemente, 155.472 Freiheitsgrade).
  Verlaufsprotokoll: alle 4 Iterationen `verfahren = "mehrgitter"`, `rueckfaelle_zustand/adjungiert = 0`,
  Summen 0/0; CG-Schritte Zustand 8/8/8/8, Adjungierte 5/5/4/4; 2,2 bis 2,6 s je Iteration.
- **Festigkeitsprüfung des binarisierten Ergebnisses schlug fehl** (AMG-Meldung, Residuum 52 nach 2000
  Schritten; das Netz besteht aus 2 losen Teilen). Nachgeprüft am selben Dichtefeld mit Schwelle 0,3972:
  `verfahren="amg"` (alter Standard) und `"automatisch"` scheitern **gleich** (Residuum 1,983 nach 2000
  Schritten, 267 s gegen 252 s). Kein Effekt der Umstellung, sondern der lose Teil eines Entwurfs nach
  4 Iterationen. Das Mehrgitter fiel dort auf AMG zurück (die Meldung kommt aus AMG).

### Angenommen oder offen

- **Die Einzellösungen außerhalb der Schleife** (Festigkeitsprüfung, Nachweis am Voxelmodell, Orientierung,
  Planer, Nachrechnung) rechnen jetzt ebenfalls mit dem Mehrgitter. Stufe 3 hat nur die Schleife gemessen;
  dort rechneten diese Lösungen mit AMG. Gleiche Toleranz (1e-8) und Residuumprüfung, Rückfall auf AMG;
  Zeit und Rückfallhäufigkeit dort sind **nicht gemessen** [A].
- `GRENZE_DIREKT_NDOF` ist gegen AMG gemessen, nicht gegen das Mehrgitter [A].
- Deckel 180 weiter ungeprüft (nie berührt).
- `verfahren="direkt"` zusammen mit `hierarchie_halten=True` oberhalb der Grenze nimmt still den gehaltenen
  AMG (bestehendes Verhalten, nicht geändert).

### Durchsicht

1. **Analyse.** Geändert ist nur die Wahl in `waehle_loeser`/`faktorisieren` und eine Prüfung in
   `Funktionale`; Rechnung, Kette, Bitgleichheit und Brücken-Rückwärtsweg sind unberührt. Gemessen: Protokoll
   des kurzen Laufs (Mehrgitter, 0 Rückfälle), Gleichheit des Fehlschlags AMG/Standard an einem degenerierten
   Feld. Angenommen: siehe oben (Einzellösungen, Grenze). Nicht mehr unbesehen gültig: Befunde und Spikes,
   die ohne Verfahrensangabe "den AMG" messen (`spikes/iteration_profil.py` misst jetzt das Mehrgitter, seine
   AMG-Hüllen bleiben leer); Spikes mit `hierarchie_halten=True` ohne `verfahren="amg"` (`halten_lauf.py`,
   `mtop_vergleich.py`, `amg_lauf_vergleich.py` und `screening_bauteiltypen.py` im Halten-Fall) brechen
   oberhalb der Grenze jetzt mit der neuen Meldung ab. `amg_bsr_lauf.py` überschreibt `faktorisieren` ohne
   `skalierung` (schon vorher unverträglich).
2. **Aufräumen.** Docstrings und Kommentare, die "Standard bleibt AMG" sagten, angepasst (`loeser.py`,
   `mehrgitter.py`, `operator.py`, `lauf.py`, `plan_multigrid.md`, Testdocstrings). Spike-Bestand bewusst nicht
   angefasst (Stufe 4). `docs/konzept.md` nicht geändert: Es nennt AMG nicht als Standard; Zeile 103
   (`LinearSolver`: "was auf deinem Rechner gewinnt, entscheidet M0") verweist auf die M0-Entscheidung,
   Zeilen 402 und 661 beschreiben nur Spike A.
3. **Optimierung.** Nichts optimiert. Die Mehrgitterstruktur entsteht nur oberhalb der Grenze und nur mit
   Skalierung (keine Kosten für kleine Aufgaben).
4. **Richtigkeit.** pytest grün, Ruff sauber. Durchsicht gegen den Plan: Regel und Ausnahmen (Tetraeder,
   ohne Skalierung, `hierarchie_halten`) entsprechen dem Auftrag; die Fehlermeldung nennt den Ausweg.

### Tests

Neu (`tests/test_mehrgitter.py`, `TestWahl`): Standard über der Grenze mit Struktur → Mehrgitter, ohne
Struktur → AMG, unter der Grenze → direkt (auch mit Struktur); Operator mit Skalierung → Mehrgitter;
`"amg"` erzwingt AMG; `hierarchie_halten` mit Standard über der Grenze → Fehler mit `verfahren='amg'`;
mit `"amg"` weiter möglich; unter der Grenze folgenlos. `tests/test_loeserprotokoll.py`: Produktlauf ohne
Verfahren schreibt `"mehrgitter"` und 0 Rückfälle; `"amg"` erzwingbar im Protokoll.
`tests/test_tetfunktionale.py`: Tetraederpfad über der Grenze rechnet mit AMG.
Umgestellt: `test_hierarchie_halten.py::test_dasselbe_ergebnis_wie_ohne_halten` (beide Läufe
`verfahren="amg"`); `test_mehrgitter.py::test_standard_bleibt_amg` → `test_ohne_skalierung_bleibt_der_standard_amg`
(gleicher Inhalt, Name stimmte nicht mehr); `test_warmstart_fortsetzen.py::test_fortgesetzt_wie_durchgehend`
parametrisiert über `"automatisch"` (jetzt Mehrgitter) und `"amg"`, damit die AMG-Fortsetzung geprüft bleibt.

## Brücke rückwärts: Gewichte vor der Adjungierten bündeln (Mess-Spike, 03.11.2026)

Frage: Wie viel spart es, in `_bruecken_rueckwaerts` die Beiträge aller Ankerpaare je Verschiebung vor der
Multiplikation mit `nach_traeger` aufzusummieren (Σ_k shift_v(nt·W_k) = shift_v(nt·Σ_k W_k))? Skript:
`spikes/bruecke_buendeln.py` (Interpreter `so_pardiso_venv`). Produktcode unverändert; die Fassungen werden nur
im Prozess an die Instanz gebunden.

Fassungen: **heute**; **A** = gebündelt (Gewichte je Verschiebung (sy, sx), getrennt nach `nach_anker` und
`nach_x`, gleiche Verschiebung aus verschiedenen Richtungen zusammengelegt; je Adjungierter `m = nt·vor`, dann
Multiplizieren und Verschieben je Verschiebung); **B** = A plus geteilte Potenz (`u = t/teiler_k` und `u^(P-1)`
einmal, `u^P` als `u^(P-1)·u`, statt in `_normierter_anteil` und für die Gewichte getrennt).

Zustand: Checkpoint `ergebnisse/amg_150_frisch_checkpoint.npz` (Iteration 150, β = 16, Kennung passt), Kette
vorwärts bis vor den Überhangfilter; Gitter 153 × 27 × 77, 270.525 aktive, 132 Brückenpaare; 3 Adjungierte wie in
`Funktionale.auswerten` (Nachgiebigkeit, 1 Lastfall Festigkeit, Volumen; die ersten zwei zufällig, das Volumen
echt). Durchlauf gemerkt wie in der Iteration.

### Gemessen (perf_counter, je Runde alle drei Fassungen, Reihenfolge rotiert, 1 Aufwärmrunde verworfen, n = 7)

| Fassung | backward_many s (Std, min–max) | darin Brücke s (Std) | Brücke gegen heute |
|---|---:|---:|---:|
| heute | 9,458 (0,071; 9,383–9,591) | 9,392 (0,070) | – |
| A | 7,125 (0,047; 7,086–7,213) | 7,058 (0,047) | −24,9 % |
| B | 6,161 (0,023; 6,126–6,194) | 6,094 (0,023) | −35,1 % |

- In A und B kostet das Anwenden (alle 3 Adjungierten, alle Schichten) nur 0,262 s; die Vorbereitung der Gewichte
  (Kandidaten, Normierung, Potenzen) 6,80 s (A) bzw. 5,83 s (B). Je Schicht 111,5 Verschiebungen.
- **Die erwartete Spanne 9,3 → 2 bis 4 s wird nicht erreicht:** Der adjungiertenabhängige Teil war nur rund
  2,3 s; der Rest ist adjungiertenunabhängig.
- Störung: Während der Messung lief ein Lauf des anderen Agenten (`strukturoptimierer rechne`, ein Kern).
  CPU/Wand 0,996 bis 0,998, Streuung unter 1 %, die heutige Brücke (9,39 s) liegt wie im Restprofil vom 02.11.
  (9,3 bis 9,4 s). Der Vergleich ist durch die verschachtelte Reihenfolge fair; Wiederholung bei ruhigem Rechner
  steht aus.

### Abweichung gegen heute (echter Zustand)

heute zweimal gerechnet bitgleich. A und B: max abs 1,15e-14 (Adj. 0/1, max|heute| 11,3) bzw. 3,5e-18 (Volumen,
max|heute| 4,3e-3), **relativ zu max|heute| 0,8e-15 bis 1,0e-15**; kein Element über 1e-13·max; elementweise
relativ (|heute| > 1e-6·max) höchstens 8,8e-13 (kleine Werte), 99,9-%-Quantil 2,8e-15; etwa 18.000 von 270.525
Elementen nicht bitgleich, kein Vorzeichenwechsel.

### Gradiententest (Richtungsableitung, 3 Adjungierte × 3 Richtungen, zentrale Differenzen)

| Gitter | Paare | h = 1e-5 max (Median) | h = 1e-6 max (Median) |
|---|---:|---|---|
| 9×7×6, h 1, L 4 | 14 | 1,78e-5 (1,1e-7) | 1,84e-7 (1,1e-9) |
| 10×8×6, h 1, L 6, fest + leer | 42 | 4,6e-7 (1,3e-7) | 3,7e-9 (1,3e-9) |
| 12×6×5, h 0,5, L 3,5 | 54 | 2,1e-7 (2,7e-8) | 2,1e-9 (2,8e-10) |

Heute, A und B gleich in allen angegebenen Stellen; A/B gegen heute 1,5e-16 bis 5,8e-16 relativ zu max.

### Speicher (tracemalloc, Spitze während backward_many)

heute 22,7 MB, A 22,8 MB, B 23,2 MB: kein nennenswerter Zusatzspeicher (Bündelung je Schicht, nicht über alle
Schichten; die frühere Schätzung „gut 400 MB" galt für das Bündeln über alle Schichten).

### Offen / Haken

- Nicht bitgleich (≈1e-15 relativ); der Docstring von `_bruecken_rueckwaerts` fordert Bitgleichheit → Entscheidung
  des Nutzers. **Erledigt 13.11.2026:** Der Nutzer hat die Entscheidung freigegeben („wie es am meisten Sinn macht"), das Bündeln steht im Produkt (Abschnitt „Offene Punkte nach der Prüfung des Kimi-Funds" am Ende).
- Profil der verbleibenden 5,8 s (B) nicht gemessen (Teil e des Spikes vorbereitet, `--teile profil`).
- Gewinn je Iteration geschätzt aus den Zahlen oben: 2,3 s (A) bzw. 3,3 s (B) von etwa 27 s.
- Wiederholung der Zeitmessung bei ruhigem Rechner.

### Brücke rückwärts: Profil und bitgleiche Einsparung (03.11.2026, Spike, kein Produktcode)

Spike `spikes/bruecke_buendeln.py`, Teile `zeit,speicher`, `abweichung`, `profil`, `bloecke`.
Echter 1-mm-Zustand (Checkpoint `amg_150_frisch`, Iteration 150, Gitter 153 x 27 x 77,
132 Brückenpaare, 3 Adjungierte), Umgebung `so_pardiso_venv`. Der Rechner war ruhig (nur ein
untätiger uvicorn-Prozess eines anderen Projekts, Last 4 %), Reihenfolge rotiert, ein
Aufwärmlauf verworfen, n = 7.

**Wiederholung bei ruhigem Rechner.** Sie bestätigt die gestörte Messung (9,392 s / A 7,058 s /
B 6,094 s) bis auf weniger als 1 %. Gemessen wurde zweimal: heute 9,412 ± 0,090 s und 9,359 ± 0,042 s
je `backward_many` (Brücke 9,348 und 9,294 s), A 7,056 und 7,024 s (−25 %), B 6,088 und 6,086 s (−35 %).
A und B bleiben nicht bitgleich.

**Profil der heutigen Fassung.** Gemessen an einer im Prozess gebundenen, ausgeschriebenen Kopie
mit perf_counter-Blöcken; ihre Ergebnisse sind bitgleich zum Produktcode, die Uhren kosten
etwa 3 % (9,615 s statt 9,29 s). Je Aufruf: 75 Schichten, 9.900 Paare, davon 132 mit
Kandidat überall null, 75.184 Terme.

| Block | Zeit [s] | Anteil |
|---|---:|---:|
| Zurückstreuen je Adjungierter (`nach_k`/`faktor` 0,387; `faktor*Gewicht` 0,618; `_versetzt_zurueck` 1,561; `+=` 0,411) | 2,977 | 31,0 % |
| Ganzzahlige Potenzen `_hoch` (`u^P` in der Normierung 0,930; `u^(P-1)` als Gewichte 1,228; `gemeinsam_k` 0,198) | 2,356 | 24,5 % |
| Vorfaktor der Normierung (2 × `pow` mit nicht ganzem Exponenten, `where`) | 1,233 | 12,8 % |
| `_brueckenkandidat` | 0,926 | 9,6 % |
| `_brueckenvorrat` | 0,589 | 6,1 % |
| Normierung sonst (größter Betrag 0,291; any/where/Nullfeld 0,213; Summe 0,184) | 0,688 | 7,2 % |
| Divisionen `t/teiler_k` (Normierung 0,221; Gewichte 0,240, dieselbe Rechnung zweimal) | 0,461 | 4,8 % |
| `np.any`-Prüfungen | 0,218 | 2,3 % |
| Python-Verwaltung (Listen) | 0,145 | 1,5 % |
| Kopf und Schluss | 0,021 | 0,2 % |

Von der Adjungierten hängen nur die Zeilen „Zurückstreuen“ und „Python-Verwaltung“ ab
(3,1 s); 6,5 s sind adjungiertenunabhängig. Laut cProfile sind 226.677 Aufrufe von
`_versetzt_zurueck` und 246.126 von `zeros_like` dabei. Bei 4.131 Zellen je Schichtfeld
entscheidet der feste Aufwand je NumPy-Aufruf, nicht die Rechnung.

**Bitgleiche Fassungen.** Maßstab: `np.array_equal` auf allen drei Adjungierten im echten
Zustand, dazu max. Abweichung 0 in den drei kleinen Gradiententestfällen.

| Fassung | Inhalt | backward_many [s] | Brücke [s] | Änderung Brücke | bitgleich |
|---|---|---:|---:|---:|---|
| heute | Produktcode | 9,359 ± 0,042 | 9,294 | – | – |
| A | Gewichte gebündelt | 7,024 ± 0,029 | 6,959 | −25,1 % | nein |
| B | A + `u^P = u^(P-1)·u` | 6,086 ± 0,036 | 6,021 | −35,2 % | nein |
| C | Division einmal, Quadratkette für `u^P`/`u^(P-1)` geteilt, `nt*vor` je Schicht, Streuen nur auf dem Ausschnitt | 8,528 ± 0,047 | 8,464 | −8,9 % | **ja** |
| D | C + gestapelt (Terme eines Paares, 3 Adjungierte als Achse 0) | 6,701 ± 0,101 | 6,616 | −28,8 % | **ja** |

Speicherspitze (tracemalloc): heute 22,7 MB, C 22,7 MB, D 24,4 MB.

Warum C und D bitgleich bleiben: Die Quadrate `u, u², u⁴, …` hängen nicht vom Exponenten ab,
und die Bits werden in derselben Reihenfolge wie in `_hoch` aufmultipliziert. Gestapelt
werden nur elementweise unabhängige Operationen (Multiplikation, Division, Betrag, exaktes
Maximum). Die Summe `normiert` und die Additionen in die Ziele laufen je Element in derselben
Reihenfolge wie heute. Das Streuen auf dem Ausschnitt lässt nur das `+ 0.0` außerhalb weg;
das kann höchstens `-0.0` in `+0.0` ändern, was `np.array_equal` als gleich wertet.

Nicht bitgleich möglich: `u^P` aus `u^(P-1)·u` (B, andere Rundung), das Bündeln über Paare
(A, andere Summationsreihenfolge) und das Teilen der Potenzen über Paare hinweg (`teiler_k` ist
je Paar verschieden). Der Vorfaktor mit seinen zwei nicht ganzzahligen `pow` (12,8 %) und der
Kandidat (9,6 %) lassen sich bitgleich nicht verkleinern; der Kandidat bliebe nur gespeichert
aus dem Vorwärtslauf übrig, und darauf verzichtet der Produktcode bewusst (Speicher).
C allein bringt wenig: Ein Ausschnitt-Slice kostet auf 4.131 Zellen etwa so viel wie die
volle Feldoperation.

**Je Iteration (geschätzt, nicht gemessen).** Wenn `backward_many` wie in
`Funktionale.auswerten` einmal je Iteration mit drei Adjungierten läuft und der Zustand von
Iteration 150 typisch ist, spart D etwa 2,7 s je Iteration bei 1 mm, bitgleich.

**Annahmen und Haken.**
- [A] Die Einsparung von D kommt aus weniger Aufrufen bei kleinen Schichtfeldern. Bei
  größeren Schichten (feineres Netz, größere Bauteile) bestimmt eher die Speicherbandbreite
  die Zeit (vgl. `_hoch`-Docstring); dort kann der Gewinn kleiner ausfallen. Gemessen ist nur
  der 1-mm-Zustand.
- Die Bitgleichheit ist an einem Zustand und drei kleinen Fällen gemessen, nicht allgemein
  bewiesen. Die Begründung oben setzt voraus, dass NumPy Multiplikation und Division auch
  mit Broadcasting und SIMD korrekt rundet (IEEE 754).
- `_potenzen` wiederholt den Algorithmus von `_hoch`. Bei einer Übernahme gehört die
  Quadratkette in `_hoch` selbst (eine Stelle, Lektion 27).
- D schreibt `nach_x[schicht]` über einen kopierten Stapel und am Ende zurück. Bei einer
  Übernahme braucht das einen eigenen Test (`np.array_equal` gegen die heutige Fassung) im
  Testsatz.
- D mit Bündelung (A/B) zu kombinieren ist nicht gemessen und wäre nicht bitgleich.

### Brücke rückwärts: Fassung D im Produkt (03.11.2026)

Übernommen: die im Spike `spikes/bruecke_buendeln.py` gemessene bitgleiche Fassung D in
`Ueberhangfilter._bruecken_rueckwaerts` (`src/strukturoptimierer/manufacturing/ueberhang.py`).
Der Vorwärtsweg und alle öffentlichen Signaturen bleiben unverändert.

Was sich geändert hat:
- `_hoch_mehrere(basis, exponenten)`: eine Quadratkette für mehrere Exponenten, die Bits
  werden je Exponent in derselben Reihenfolge wie bisher aufmultipliziert. `_hoch` ruft
  sie mit einem Exponenten auf. Der Algorithmus steht damit an einer Stelle; die Kopie
  `_potenzen` im Spike ist gelöscht (Lektion 27).
- `_normierung(terme_stapel, q, mit_gewichten)`: Normierung auf einem Stapel von Termen,
  wahlweise mit den `(t/M)^(P-1)` als Gewichten. `_normierter_anteil` (Signatur
  unverändert) ruft sie auf, dadurch steht die Normierung nur einmal im Code.
- `_ausschnitt(ny, nx, dy, dx)`: die Fensterrechnung, gemeinsam für `_versetzt`,
  `_versetzt_zurueck` und das neue `_produkt_zurueck_dazu` (Streuen nur auf dem Ausschnitt,
  mit der Achse der Adjungierten vorn).
- `_bruecken_rueckwaerts`: Adjungierte als Achse 0 gestapelt, Terme eines Paares als
  Stapel (`np.stack(k.terme)`, die Reihenfolge kommt also aus dem Kandidaten selbst und
  wird nicht ein zweites Mal hergeleitet). `nach_x[schicht]` wird in einen Stapel kopiert
  und am Ende zurückgeschrieben. Die Klammerung `(nt * vor) * gemeinsam_k` bleibt. Paare,
  deren Terme alle null sind, werden übersprungen (vorher wurden dort nur Nullen addiert).

**1. Analyse – gemessen und angenommen**

Gemessen (Spike `bruecke_buendeln`, Teile `gradient,abweichung,zeit,speicher`, Fassungen
`heute,produkt,D`; echter 1-mm-Zustand `amg_150_frisch`, Iteration 150, Gitter 153 x 27 x 77,
132 Brückenpaare, 3 Adjungierte; `so_pardiso_venv`; CPU-Last vor dem Lauf 2 %; Reihenfolge
rotiert, ein Aufwärmlauf verworfen, n = 7). „heute“ ist jetzt die eingefrorene alte Fassung
`_bruecken_rueckwaerts_referenz` aus `tests/test_bruecke_rueckwaerts_bitgleich.py`.

| Fassung | backward_many [s] | Brücke [s] | Änderung gesamt | Speicherspitze |
|---|---:|---:|---:|---:|
| heute (alt, Referenz) | 9,329 ± 0,028 | 9,260 ± 0,028 | – | 22,7 MB |
| produkt (neu) | 6,891 ± 0,024 | 6,823 ± 0,024 | −26,1 % (Brücke −26,3 %) | 23,4 MB |
| D (Spike, zum Vergleich) | 6,943 ± 0,108 | 6,825 ± 0,076 | −25,6 % (Brücke −26,3 %) | 24,4 MB |

- Bitgleich am echten Zustand: `np.array_equal` Produkt gegen alt für alle drei Adjungierten
  wahr, 0 von 270.525 Elementen verschieden. In den drei kleinen Gradiententestfällen ist die
  max. Abweichung 0, und die Richtungsfehler sind identisch zu alt (z. B. 10x8x6 L6 fest+leer:
  max 4,59e-7 bei h = 1e-5, 3,74e-9 bei h = 1e-6).
- Der Vorher-Wert aus dem Profil-Lauf (9,359 ± 0,042 s, Brücke 9,294 s) wird mit 9,329 s auf
  0,3 % bestätigt. Die Spike-Fassung D kam heute auf −26,3 % Brücke statt −28,8 % beim ersten
  Lauf. Beim Vergleich innerhalb desselben Laufs sind Produkt und Spike-D gleich schnell.
  Maßgeblich ist der Vergleich im selben Lauf: **−26,3 % Brückenzeit, 2,44 s je backward_many**.
- Die Speicherspitze steigt um 0,7 MB (22,7 auf 23,4 MB) und bleibt damit unter Spike-D.

Angenommen, bleibt vorgemerkt:
- [A] Je Iteration spart das etwa 2,4 s bei 1 mm. Das gilt, wenn `backward_many` einmal je
  Iteration mit drei Adjungierten läuft und Iteration 150 typisch ist. Nicht als volle
  Iteration gemessen.
- [A] Bei größeren Schichten (feineres Netz, größere Bauteile) kann der Gewinn kleiner
  ausfallen, weil dort eher die Speicherbandbreite zählt. Gemessen ist nur 1 mm.
- Die Bitgleichheit ist an einem echten Zustand und an den Testfällen gemessen, nicht
  allgemein bewiesen. Die Begründung setzt IEEE-Rundung je Element auch bei Broadcasting/SIMD
  voraus.
- Geändert ist nur das Vorzeichen der Null: Außerhalb des Ausschnitts fällt `+ 0.0` weg,
  dort kann `-0.0` stehen bleiben, wo vorher `+0.0` stand. `np.array_equal` wertet das als
  gleich, ein Vergleich auf Bitmuster nicht.

Was nicht mehr unbesehen gilt:
- Die Blocktabelle „Profil der heutigen Fassung“ beschreibt jetzt die alte Fassung. Ein
  Profil des neuen Codes fehlt.
- `tests/test_ganze_potenz.py::test_gleiche_ableitung_wie_mit_pow` ersetzt per monkeypatch
  `modul._hoch`. Die Potenzen des Brückenkandidaten laufen jetzt über `_hoch_mehrere` und
  werden davon nicht mehr ersetzt. Der Test bleibt grün (Toleranz 1e-12), prüft dort aber
  weniger als vorher.

**2. Aufräumen**
- Spike: `_potenzen` gelöscht, C und D nutzen `_hoch_mehrere` aus dem Produkt. „heute“ ist die
  eingefrorene Referenz aus dem Test, „produkt“ ist neu dazugekommen. Mit `--fassungen` lassen
  sich die Läufe auf einzelne Fassungen beschränken.
- Überholt im Spike: Fassung C (ganz in D enthalten) und die Spike-Fassung D (jetzt
  Produkt). A und B sind als nicht bitgleich verworfen. Den Spike nur noch für Vergleiche
  gegen die Referenz behalten; A/B/C/D können weg, sobald niemand mehr darauf zurückgreift.
- Die Fensterrechnung stand vorher zweimal (`_versetzt`, `_versetzt_zurueck`), jetzt einmal
  in `_ausschnitt`.
- Offen: `backward_many` (Gl. 14) rechnet `anteile = _hoch(term / teiler, P-1)` noch getrennt
  von der Normierung. Über `_normierung(..., mit_gewichten=True)` ließe sich das bitgleich
  teilen. Es lag nicht im Auftrag, und die Referenz deckt diesen Weg nicht ab (sie ersetzt
  nur die Brücke). Der Restanteil außerhalb der Brücke beträgt 0,07 s je backward_many,
  der Gewinn wäre also klein.

**3. Optimierung**
- Vorher 9,329 ± 0,028 s, nachher 6,891 ± 0,024 s je `backward_many` (3 Adjungierte, 1 mm,
  n = 7, im selben Lauf gemessen): −26,1 %, bitgleich.

**4. Richtigkeit**
- `python -m pytest`: 2543 bestanden (8:25 min).
- Neu: `tests/test_bruecke_rueckwaerts_bitgleich.py` mit eingefrorener Referenz
  (Stand vor 03.11.2026, Commit 9dd75bb). Darin: `backward_many` mit 1 und 3 Adjungierten auf
  fünf Gittern (h 0,5/1/2, L 3,5 bis 8, feste und leere Zonen) und fünf Entwürfen (grau, scharf,
  halb null, null, eins), dazu P = 7, 3 und 2,5. Ein direkter Aufruf je Schicht prüft
  vorbelegtes `nach_x` (andere Schichten unberührt), die Reihenfolge der Adjungierten,
  unberührte Eingaben und den Fall „alle Terme null“. Weiter: `_normierter_anteil` gegen die
  Referenz sowie `_hoch_mehrere` und `_hoch` gegen das alte `_hoch` für die Exponenten −2 bis
  66, halbe Exponenten und Paare (P, P−1). Die Basen enthalten ±0, sehr kleine bis subnormale
  Werte und solche knapp über 1. Vor der Änderung waren 14 Tests rot (die `_hoch_mehrere`-Tests,
  die Funktion fehlte). Die 24 Bitgleichheitstests waren schon vorher grün, weil sie den
  damaligen Code mit seiner eigenen Kopie verglichen.
- Unverändert und grün: `test_ueberhang*.py`, `test_backward_many.py`, `test_ganze_potenz.py`.
- `ruff check .` und `ruff format --check .`: sauber, auch der Spike.
- Durchsicht gegen das Konzept: Die Formeln sind unverändert (Langelaar Gl. 13/14,
  Brückenkandidat und Normierung wie gehabt). Geändert hat sich nur die Ausführungsreihenfolge
  elementweise unabhängiger Operationen. Rand- und Zonenbehandlung (`_leer` setzt den Anker
  auf null, fest bleibt offen) sind wörtlich übernommen.

## Auslastung am Netz gegen Zonenweite und Glättungsradius (03.11.2026)

Anlass: Teil A der Streuungsmessung (02.11.2026) fand das Maximum der Netz-Auslastung in allen 8 Nachweisen am
Rand der Ausnahmezone eines Lagers. Vermutung: Die Kennzahl misst den Abfall der Lasteinleitungsspitze, nicht das
Bauteil. Skript: `spikes/auslastung_zone.py` (Unterbefehle `rechne`, `voxel`, `auswerten`; Interpreter
`so_pardiso_venv`). Produktcode unverändert. Rohdaten im Scratchpad gehen verloren; die Zahlen stehen hier.

Weg: wie `spikes/nachweis_streuung.py` (Produktweg `baue_aufgabe`, `fertiges_netz` aus `dichtefeld.npz`,
`nachweis_am_netz`, Kante 2 mm, PARDISO). Je Netz eine Lösung; gespeichert werden rohe Auslastung, Mittelpunkt,
Volumen je Tetraeder und `Auswahl.abstand` zu jedem Lager und zur Kraft. Ausgewertet mit den Produktfunktionen
(`glaette_im_radius`, `_ausgenommen_um_auswahl`). 4 frische Netze je Entwurf (Mehrgitter-Lauf 02.11., AMG-Lauf
01.11.), nacheinander. „Zone z“ heißt: ausgenommen ist jedes Tetraeder mit Abstand ≤ z zur Zylinderfläche einer
Lager- oder Kraftauswahl (nicht zur Achse).

**Reproduktion:** In allen 8 Netzen gibt Zone 3 mm / R = 1 mm die Produktzahl **bitgleich** wieder (Differenz 0),
Glättung und Ausnahmemaske sind identisch mit denen des Produktlaufs. Voxel: 0,047118 (MG) und 0,047200 (AMG),
gleich den Laufwerten 0,04712 und 0,0472.

### F1/F3: Auslastung über Zone und Radius (beide Entwürfe gepoolt, n = 8, Mittel ± Std relativ)

| Zone mm | R = 0 (roh) | R = 0,5 | R = 1 (Produkt) | R = 2 | R = 3 |
|---|---|---|---|---|---|
| 1 | 0,1370 ± 21,7 % | 0,1201 ± 9,1 % | 0,0924 ± 2,5 % | 0,0749 ± 1,8 % | 0,0647 ± 1,2 % |
| 2 | 0,0749 ± 15,6 % | 0,0727 ± 11,1 % | 0,0701 ± 6,2 % | 0,0646 ± 1,7 % | 0,0591 ± 0,9 % |
| **3** | 0,0554 ± 0,9 % | 0,0554 ± 0,9 % | **0,0555 ± 1,6 %** | 0,0542 ± 1,0 % | 0,0531 ± 0,6 % |
| 4 | 0,0494 ± 0,4 % | 0,0494 ± 0,4 % | 0,0493 ± 0,6 % | 0,0487 ± 0,5 % | 0,0477 ± 0,3 % |
| 5 | 0,0448 ± 1,1 % | 0,0447 ± 0,7 % | 0,0447 ± 0,8 % | 0,0443 ± 0,5 % | 0,0436 ± 0,6 % |
| 6 | 0,0424 ± 3,9 % | 0,0412 ± 0,7 % | 0,0411 ± 0,5 % | 0,0407 ± 0,7 % | 0,0403 ± 0,6 % |
| 8 | 0,0420 ± 5,2 % | 0,0378 ± 1,6 % | 0,0354 ± 0,6 % | 0,0352 ± 0,2 % | 0,0349 ± 0,6 % |
| 10 | 0,0420 ± 5,2 % | 0,0378 ± 1,6 % | 0,0332 ± 1,1 % | 0,0311 ± 0,4 % | 0,0309 ± 0,4 % |
| 15 | 0,0420 ± 5,2 % | 0,0378 ± 1,6 % | 0,0332 ± 1,1 % | 0,0300 ± 0,6 % | 0,0281 ± 0,3 % |

Je Entwurf getrennt (R = 1): Zone 3 AMG 0,05552 ± 2,02 %, MG 0,05540 ± 1,35 %; Zone 4 0,04924 ± 0,66 % /
0,04930 ± 0,62 %; Zone 6 0,04116 ± 0,57 % / 0,04094 ± 0,31 %; Zone 10 0,03316 ± 1,60 % / 0,03314 ± 0,31 %.

**Ort des Maximums (R = 1), alle 8 Netze:**
- Zone 1 bis 8: **immer am Zonenrand eines Lagers**, Abstand zur Fläche z + 0,00 bis 0,31 mm. Bei Zone 1 bis 3 an
  Lager 1 oder 2 und entlang der Achse springend (Zone 3: l = −10,3 bis +12,2 mm, also an den Stirnseiten wie in
  der Mitte); ab Zone 4 nur noch Lager 1, mittig (l = −6,1 bis +6,3 mm).
- Zone 10 und 15: **im Inneren**, in allen 8 Netzen an derselben Stelle der Struktur (x ≈ 51,6 bis 52,6, z ≈ 67,8
  bis 70,3 mm, an einer der beiden Seitenflächen y ≈ 1,4 bis 2,4 oder 21,0 bis 23,2 mm), 40,2 bis 41,2 mm vom
  nächsten Lager. Das Voxelmodell hat sein Maximum bei Zone 10 an derselben Stelle ((52,5; 2,5 bzw. 22,5; 69,5)).
- Roh (R = 0) ab Zone 8: Maximum in Splittertetraedern (Volumen 0,035 bis 0,10 mm³ gegen Median 0,72 mm³) bei x ≈
  40,7, z ≈ 60,2 mm an den Seitenflächen; Streuung 5,2 %. Ohne Glättung ist die Kennzahl unbrauchbar; R = 0,5
  glättet bei 2-mm-Tetraedern kaum (bei Zone 3 und 4 gleich R = 0).

### F2: Abklingkurve (R = 1, Maximum im Band [d, d+1) mm, Mittel über 4 Netze)

| d mm | Lager 1 (MG / AMG) | Lager 2 (MG / AMG) | Kraft (MG / AMG) |
|---:|---|---|---|
| 0 | 0,1022 / 0,1020 | 0,1027 / 0,1017 | 0,0518 / 0,0500 |
| 1 | 0,0918 / 0,0918 | 0,0877 / 0,0894 | 0,0356 / 0,0346 |
| 2 | 0,0678 / 0,0670 | 0,0679 / 0,0674 | 0,0307 / 0,0304 |
| 3 | 0,0554 / 0,0551 | 0,0551 / 0,0550 | 0,0326 / 0,0325 |
| 4 | 0,0493 / 0,0492 | 0,0482 / 0,0486 | 0,0373 / 0,0369 |
| 5 | 0,0447 / 0,0447 | 0,0441 / 0,0441 | 0,0383 / 0,0387 |
| 6 | 0,0409 / 0,0412 | 0,0398 / 0,0401 | 0,0374 / 0,0376 |
| 7 | 0,0380 / 0,0382 | 0,0365 / 0,0369 | 0,0346 / 0,0342 |
| 8 | 0,0355 / 0,0354 | 0,0341 / 0,0342 | 0,0310 / 0,0307 |
| 9 | 0,0332 / 0,0333 | 0,0316 / 0,0318 | 0,0284 / 0,0283 |
| 10 | 0,0310 / 0,0313 | 0,0299 / 0,0301 | 0,0271 / 0,0269 |
| 11 | 0,0295 / 0,0296 | 0,0283 / 0,0283 | 0,0261 / 0,0261 |
| 12 | 0,0284 / 0,0282 | 0,0270 / 0,0270 | 0,0252 / 0,0250 |
| 13 | 0,0274 / 0,0274 | 0,0259 / 0,0260 | 0,0245 / 0,0243 |
| 14 | 0,0266 / 0,0264 | 0,0251 / 0,0256 | 0,0264 / 0,0266 |
| 15 | 0,0259 / 0,0256 | 0,0244 / 0,0251 | 0,0287 / 0,0285 |
| 16–20 | 0,0251 → 0,0221 / 0,0247 → 0,0219 | 0,0239 → 0,0223 / 0,0246 → 0,0226 | 0,0257 bis 0,0264 / 0,0256 bis 0,0274 |
| 21–25 | 0,0227 bis 0,0257 / 0,0221 bis 0,0253 | 0,0229 bis 0,0261 / 0,0221 bis 0,0253 | 0,0278 bis 0,0289 / 0,0271 bis 0,0303 |
| 26–30 | 0,0267 bis 0,0298 / 0,0277 bis 0,0300 | 0,0247 bis 0,0298 / 0,0248 bis 0,0299 | 0,0258 bis 0,0275 / 0,0253 bis 0,0273 |

Die Lagerkurven fallen von d = 0 bis etwa 13 mm **streng monoton** (0,102 → 0,027), etwa 11 %/mm bei d = 3 mm;
danach schwanken sie zwischen 0,022 und 0,030 (andere Teile der Struktur im selben Abstandsband).
Ein Plateau gibt es an den Lagern nicht; die Kennzahl wird ab einer Zone von etwa 9,5 bis 10 mm konstant, weil
dort das Strukturmaximum (0,0332 bei R = 1, ≈ 41 mm vom Lager) die Lagerkurve überholt. Die Kraftzone liegt überall
unter den Lagerkurven und bestimmt die Kennzahl bei keiner Zone.

### F4: Voxelseite (entscheidende Stufe, 26-Nachbar-Glättung des Produkts)

Die Produktzone des Voxelmodells (getroffene Elemente + 2 Lagen) nimmt Materialelemente bis 4,52 mm Abstand
(Mittelpunkt zur Auswahlfläche) aus und bewertet ab 4,01 mm; **sie entspricht etwa einer 4-mm-Zone, nicht 3 mm**.
Voxelkurve (Lager 1, MG): d = 0/1/2: 0,0555/0,0593/0,0616, dann monoton 0,0526 (3), 0,0471 (4), 0,0431 (5),
0,0398 (6), 0,0345 (8), 0,0307 (10), 0,0277 (12), 0,0245 (15); AMG innerhalb ±0,3 % gleich.

| Zone mm | Netz R = 1 (MG) | Voxel, Lagen (Produkt) | Netz/Voxel | Voxel, mm-Zone | Netz/Voxel |
|---:|---:|---:|---:|---:|---:|
| 1 | 0,0923 | 0,0616 | 1,500 | 0,0616 | 1,500 |
| 2 | 0,0711 | 0,0526 | 1,351 | 0,0616 | 1,155 |
| **3** | 0,0554 | 0,0471 | **1,176** | 0,0526 | 1,052 |
| 4 | 0,0493 | 0,0431 | 1,144 | 0,0471 | 1,046 |
| 5 | 0,0447 | 0,0398 | 1,125 | 0,0431 | 1,038 |
| 6 | 0,0409 | 0,0369 | 1,109 | 0,0398 | 1,030 |
| 8 | 0,0355 | 0,0324 | 1,093 | 0,0345 | 1,028 |
| 10 | 0,0331 | 0,0314 | 1,056 | 0,0314 | 1,056 |
| 15 | 0,0331 | 0,0314 | 1,056 | 0,0314 | 1,056 |

AMG: Verhältnisse 1,499 / 1,311 / 1,176 / 1,141 / 1,123 / 1,113 / 1,089 / 1,055 / 1,055 (Lagen) und 1,02 bis 1,06
bei mm-Zone ab 3 mm. Geschützte Zone ausnehmen oder nicht ändert die Voxelwerte bei mm-Zone nicht.

### F5: Reihenfolge der Entwürfe

MG/AMG − 1 bei R = 1: −0,13 / +2,83 / −0,22 / +0,14 / +0,03 / −0,52 / +0,17 / −0,06 / −0,06 % für Zone 1 / 2 / 3 /
4 / 5 / 6 / 8 / 10 / 15; die Bereiche überlappen bei jeder Zone. **Keine Zone unterscheidet die Entwürfe**; die
Reihenfolge wechselt mit der Zone.

### Durchsicht

1. **Analyse.**
   - *Gemessen:* Die Vermutung ist **bestätigt**: Bei Zone 3 mm (und jeder Zone bis 8 mm) sitzt das Maximum am
     Zonenrand eines Lagers, und die Kennzahl ist der Wert einer monoton abfallenden Lasteinleitungskurve an der
     Stelle z (Steigung ≈ 11 %/mm bei 3 mm). Ab etwa 10 mm ist sie unabhängig von der Zone und sitzt in Netz und
     Voxelmodell an derselben Stelle der Struktur.
   - *Gemessen:* Die Netzstreuung bei Zone 3 / R = 1 ist mit n = 8 **1,6 %** (0,05432 bis 0,05655), größer als die
     0,5 bis 0,8 % aus Teil A (n = 4 je Entwurf). Der AMG-Laufwert 0,05642, in Teil A „über allen 4 frischen
     Werten“, liegt jetzt im Bereich (amg_1: 0,05655); die offene Frage aus Teil A ist damit beantwortet: kein
     seltener Ausreißer, die Streuung war mit n = 4 unterschätzt.
   - *Gemessen:* Die Netz/Voxel-Abweichung von +17,6 % (Produkt) kommt zum größten Teil aus **ungleichen Zonen**:
     Die Voxelzone reicht effektiv bis 4 mm, die Netzzone bis 3 mm. Bei gleicher mm-Zone bleiben +2,8 bis +5,6 %.
   - *Gemessen:* Die Eichsätze in `VORSCHRIFT_UNGEEICHT` (Gmsh, 24.10.) gelten für fTetWild nicht: Zone 10 statt
     6 mm senkt die Auslastung um 19 % (0,0411 → 0,0332), nicht auf die Hälfte; R = 2 statt 1 senkt sie bei Zone 3
     um 2,2 %.
   - *[A]:* Die 26-Nachbar-Glättung des Voxelmodells und die Kugel R = 1 mm am Netz gelten als vergleichbar
     breit; nicht gemessen.
   - *[A]:* Die Plateaulage (≈ 10 mm) ist eine Eigenschaft dieses Bauteils und dieses Lastfalls; für andere Bauteile
     nicht gemessen.
   - *[A]:* n = 8 schätzt eine Standardabweichung nur auf etwa Faktor 0,66 bis 2 genau; Unterschiede in der
     Streuung unter Faktor 2 sind nicht belegt.
   - Überholt: der Satz in `VORSCHRIFT_UNGEEICHT` und im Modulkopf („halbiert auf 0,424“, „Glättung über 4 statt
     2 mm auf 0,440“) als Aussage über den heutigen Vernetzer; das Stufe-3-Urteil zur Auslastung (Mittelwert
     mehrerer Nachweise statt Einzelwert) gilt weiter, mit 1,6 % statt 0,8 % als Streuung.
2. **Aufräumen.** Neu ist nur der Spike; `spikes/nachweis_streuung.py` bleibt (anderer Zweck: SHA-Prüfung der
   Kette, Zeiten). Kein toter Code im Produkt entstanden.
3. **Optimierung.** Keine. Gemessen zur Planung: ein Netz `rechne` 539 bis 601 s, Spitze 17,3 bis 19,3 GB;
   `voxel` 33,8 s Lösen, 14,2 GB Spitze; `auswerten` über 8 Netze 135 s (mit dem Aufbau der Glättungszwischenspeicher).
4. **Richtigkeit.** Produktzahl in allen 8 Netzen und beiden Voxelmodellen reproduziert (Differenz 0 bzw. unter
   der Rundung des Laufprotokolls). `ruff check` und `ruff format --check` für den Spike sauber; `python -m pytest`
   nicht gelaufen (kein Produktcode geändert).

**Vorschlag (nicht umgesetzt, Entscheidung des Nutzers):** Zwei Wege, beide mit Zahl dahinter.
(a) Netzzone auf die **effektive Voxelzone** (4 mm bei h = 1 mm, also `(NACHBARLAGEN + 2) · h`) legen: Netz/Voxel
1,144 → mit gleicher mm-Zone 1,046, Streuung 0,6 % statt 1,6 %; misst aber weiter den Abfall am Lager.
(b) Kennzahl erst **jenseits des Abklingens** (hier ≥ 10 mm): Wert unabhängig von der Zone, Ort in Netz und Voxel
gleich (Strukturmaximum), Netz/Voxel 1,056, Streuung 1,1 % bei R = 1 und 0,4 % bei R = 2. Für (b) bräuchte das
Programm eine bauteilunabhängige Regel für die Zonenweite; die gibt es noch nicht.

## Netzzone auf die effektive Voxelzone gelegt: (NACHBARLAGEN + 2) · h (03.11.2026)

Entscheidung des Nutzers: Vorschlag (a) aus dem vorigen Abschnitt. Die Ausnahmezone um Lager und Kraft im
Nachweis am Netz ist jetzt `am_netz.ausnahmezone_mm(h) = (NACHBARLAGEN + 2) · h`, bei h = 1 mm also 4 mm statt
3 mm. Glättungsradius (R = h) und Voxelseite unverändert. Der Bericht führt die Zone als Konstante mit dem Wert
des Laufs („Ausnahmezone um Lager und Kraft am Netz“). `VORSCHRIFT_UNGEEICHT` und `projekt.FEHLT_NOCH` tragen
statt der Gmsh-Zahlen vom 24.10. („halbiert auf 0,424“) die fTetWild-Messung.

`validation/festigkeit_netz.py` (Zugstab, Ebene 3) behält `(NACHBARLAGEN + 1) · h`: Dort liegen Lager und Last
auf Ebenen an Elementflächen, und dieselbe `zone_mm` legt die Lagen des Voxelmodells fest
(`auslastung_voxelmodell`, Lagen = round(z/h) − 1). Bei 3 h endet die Voxelzone genau an der Ebene im Abstand
3 h; beide Seiten nehmen denselben Bereich aus. 4 h dort hätte die Voxelseite auf 3 Lagen geändert. Ein Absatz
im Modulkopf sagt das.

**Gegenprobe** mit den Rohdaten des Spikes (8 Netze, Produktfunktion `ausnahmezone_mm` statt der Zahl 4,0):
Masken gleich, Differenz 0 in allen 8 Netzen; AMG 0,04924 ± 0,66 %, MG 0,04930 ± 0,62 %, gepoolt
0,04927 ± 0,60 % (n = 8) -- gleich der Zeile Zone 4 / R = 1 der Spike-Tabelle.

### Durchsicht

1. **Analyse.**
   - *Gemessen* (Spike 03.11., Gegenprobe oben): bei 4 mm Netz-Auslastung 0,0493, Streuung über Netze 0,6 %
     (n = 8) statt 1,6 % bei 3 mm; Netz/Voxel gegen die Produkt-Voxelzahl 1,046 (MG; AMG bei mm-Zonen ab
     3 mm 1,02 bis 1,06) statt 1,176. Die Voxelzone nimmt bis 4,52 mm aus und bewertet ab 4,01 mm.
   - *Gemessen:* Auch bei 4 mm sitzt das Maximum am Zonenrand eines Lagers; die Kennzahl misst weiter den Abfall
     der Lasteinleitung (≈ 11 %/mm bei 3 mm), nicht das Bauteil. Die Änderung macht Netz und Voxel vergleichbar,
     nicht die Kennzahl aussagekräftiger.
   - *[A]:* Die Entsprechung „Voxelzone ≈ (NACHBARLAGEN + 2) · h“ ist an **einem** Bauteil bei h = 1 mm mit
     Zylinderauswahlen gemessen. Für andere Auswahlformen und andere h ist sie abgeleitet, nicht gemessen.
   - *[A]:* 26-Nachbar-Glättung (Voxel) und Kugel R = h (Netz) gelten weiter als gleich breit; nicht gemessen.
   - *Nicht gemessen:* kein Lauf der Produktkette mit neuer Zone am echten Entwurf; die Zahlen oben sind aus den
     gespeicherten Rohdaten nachgerechnet.
   - *Gilt nicht mehr unbesehen:* Auslastungs- und Netz/Voxel-Werte früherer Läufe und Spikes mit 3-mm-Zone
     (u. a. 0,0552 bis 0,0557, „+17,6 %“, Stufe-3-Streuung 1,6 %) sind mit neuen Läufen nicht direkt
     vergleichbar; die Stufe-3-Streuung ist jetzt 0,6 % (n = 8). Das Urteil „Mittel mehrerer Nachweise statt
     Einzelwert“ gilt sinngemäß weiter, die Schwelle dafür ist mit 0,6 % neu zu bewerten. Die Spikes unter
     `spikes/` (`lasteinleitung_am_netz.py`, `loeser_vergleich.py`, `nachweis_adaptiv.py`,
     `calculix_referenz.py`) rechnen ihre Zone weiter selbst mit `(NACHBARLAGEN + 1) · h`; sie sind abgeschlossene
     Messungen und bleiben so, damit ihre Zahlen reproduzierbar sind.
2. **Aufräumen.** Die Zonenformel steht im Produkt an **einer** Stelle (`ausnahmezone_mm`), Nachweis und Bericht
   lesen sie. Der überholte Gmsh-Satz ist aus `VORSCHRIFT_UNGEEICHT`, `FEHLT_NOCH`, README und Testkopf entfernt; der
   Docstring nennt ihn als Geschichte.
3. **Optimierung.** Keine (keine Laufzeitfrage berührt).
4. **Richtigkeit.** Neue Tests (`TestDieAusnahmezoneAmNetz`: 4 mm bei h = 1, 2 mm bei h = 0,5, 8 mm bei h = 2,
   folgt `NACHBARLAGEN`, Fehlermeldung bei unbrauchbarer Kante, Nachweis benutzt die Funktion, Berichtszeile mit
   Wert des Laufs; Hinweistexte mit fTetWild-Zahlen) vorher rot (Import scheitert), nachher grün.
   `python -m pytest`: erster Lauf 2554 grün, 1 rot (`test_dokumente`: das README zitiert `FEHLT_NOCH`
   wortgleich und trug noch den Gmsh-Satz; README an beiden Stellen nachgezogen), danach `test_dokumente`,
   `test_nachweis_am_netz` und `test_cli` grün; zweiter Gesamtlauf **2555 grün** (8 min 24 s). `ruff check` und `ruff format --check` sauber. Durchsicht gegen das Konzept:
   docs/konzept.md nennt die Zonenweite am Netz nicht (nur „Elemente der Auswahl plus zwei Elementlagen“ fürs
   Voxelmodell, unverändert gültig); keine Konzeptänderung.

## Brücken- und Mindestdickenbeanstandung am Beispielbauteil: Bauteil, nicht Prüfung (Mess-Spike, 03.11.2026)

Anlass: offener Punkt vom 01.11. („ob das Bauteil oder die Prüfung die Ursache ist, ist nicht untersucht“).
Skript `spikes/beanstandungen.py` (Unterbefehle `messe`, `auswerten`, `kette`; Interpreter `so_pardiso_venv`).
Produktcode unverändert. Eingaben: gespeicherte Dichtefelder und Checkpoints der Läufe AMG 01.11. (1 mm),
Mehrgitter 02.11. (1 mm) und 3-mm-Lauf 01.11.; kein neuer Optimierungslauf.

Weg: Produktweg `baue_aufgabe`, `fertiges_netz` aus `dichtefeld.npz`; dieselbe Prüfung auf drei Stufen der
Nachbearbeitung: **fertig** (Schwelle, Taubin, CAD-Boolean = Produktnetz), **geglättet** (ohne Boolean),
**roh** (Marching Cubes ohne Glättung, ohne Boolean), alle bei der Schwelle des Laufs. Mindestdicke als Nachbau
von `finde_duenne_stellen` mit mehreren Schwellen; Brücken unverändert über `pruefe_bruecken`. Voxelseite am
binarisierten Feld (gleiche Schwelle): Öffnung je Voxelschicht auf 1/8-mm-Raster, gleiche Meldeschranke. `kette`
rechnet die Entwurfskette aus dem Checkpoint nach und trennt Projektion (ρ, vor dem Überhangfilter) von der
gedruckten Dichte (ξ, nach dem Filter).

**Reproduktion:** STL SHA-256-gleich mit `ergebnis.stl` (alle drei Läufe), zweiter Aufbau im selben Prozess
bitgleich; der Nachbau trifft die Produktzahl genau (AMG 0,7135 % / 371, MG 0,7170 % / 365, 3 mm 1,1071 % / 524).
Die Kette aus dem Checkpoint gibt das Dichtefeld mit Differenz 0 wieder (β = 16). **Beide Prüfungen laufen auf
dem Dreiecksnetz, nicht auf dem fTetWild-Netz;** dieses Netz entsteht deterministisch. „Zwei Netze“ heißt hier
deshalb zwei Entwürfe (AMG, MG), nicht zwei fTetWild-Läufe.

### Wo die Prüfungen stehen

| Prüfung | Code | Netz | Schwellen |
|---|---|---|---|
| bruecken | `manufacturing/brueckenpruefung.py`, `pruefe_bruecken`; Aufruf `projekt.py` nach `fertiges_netz` | fertiges Netz (Schwelle per Bisektion, Taubin 10 Schritte, CAD-Boolean), Schnitte in Schichtmitte, h_s = 0,2 mm | Stütze = Schicht darunter um h_s·tan 45° = 0,2 mm vergrößert; Meldung ab Spanne > L = 10 mm (beidseitig) bzw. > 0,5 L = 5 mm (einseitig); ausgesiebt: Spanne < 2 h_s, mittlere Breite < 1 h_s, Fläche < (h_s/2)² |
| mindestdicke | `manufacturing/mindestdurchmesser.py`, `finde_duenne_stellen` | dasselbe Netz, 375 Schnitte | Öffnung mit Scheibe R = 1,5·(1 − 10⁻³) mm, runde Ecken, Meldung je Rest ab 4·(1 − π/4)·R² = 1,93 mm² |

### Gemessen: Mindestdicke (Anteil der geschnittenen Fläche / Stellen)

| Entwurf, Stufe | 2,5 mm | 2,75 mm | 3,0 mm |
|---|---:|---:|---:|
| AMG, fertig | 0,473 % / 332 | 0,594 % / 356 | **0,714 % / 371** |
| AMG, geglättet | 0,441 % / 323 | 0,562 % / 344 | 0,684 % / 364 |
| AMG, roh | 0,459 % / 342 | 0,586 % / 351 | 0,683 % / 364 |
| AMG, Voxel ξ (1-mm-Schichten) | 0,718 % | 0,751 % | 0,766 % |
| AMG, Voxel ρ (vor Überhangfilter) | 0,603 % | 0,648 % | 0,659 % |
| MG, fertig | 0,477 % / 329 | 0,605 % / 353 | **0,717 % / 365** |
| MG, roh | 0,464 % / 338 | 0,591 % / 349 | 0,690 % / 366 |
| MG, Voxel ξ / ρ | 0,719 % / 0,601 % | 0,765 % / 0,636 % | 0,778 % / 0,645 % |
| 3 mm, fertig | 0,331 % / 107 | 0,435 % / 163 | **1,107 % / 524** |
| 3 mm, geglättet | 0,113 % | 0,209 % | 0,735 % |
| 3 mm, roh | 0,109 % | 0,147 % | 0,152 % |
| 3 mm, Voxel | 0 | 0 | 0 |

Lage der 371 Stellen (AMG, fertig, 3 mm; MG gleich auf ±1 Prozentpunkt), Flächenanteile von 4.999 mm²:

| Merkmal | Stellen | Fläche |
|---|---:|---:|
| **über einem Voxelrest (zu dünn schon im Voxelentwurf, ±1 Voxel)** | 338 | **90,4 %** |
| Wand/Steg (1 mm darüber und darunter Material) | 239 | 74,1 % |
| Unterseite (darunter < 10 % Material) | 93 | 18,4 % |
| Deckfläche (darüber < 10 % Material) | 39 | 7,6 % |
| ≤ 5 mm von Lager oder Kraft | 84 | 33,3 % |
| an der CAD-Haut (≤ 0,5 mm) | 24 | 9,3 % |
| unterste / oberste 1 mm | 33 | 11,8 % |
| in/an der Schutzzone | 8 | 4,9 % |

Örtliche Dicke (2 × größter Randabstand im Rest), Flächenanteil: < 1,5 mm 2,4 %, 1,5–2 mm 10,6 %, 2–2,5 mm 44,5 %,
2,5–2,75 mm 25,9 %, 2,75–3 mm 16,6 %. Höhe: 131 Stellen bei z 0–10 mm (x 3,5–40), 222 bei z 50–74 mm
(x 80–120 und x > 140 am Ring um die Kraftbohrung, dort 2,7–2,96 mm dick).

Herkunft im Voxelentwurf (AMG; MG gleich auf wenige Prozent): von 1.244 Voxeln mit Öffnungsrest in ξ liegen 860
schon in ρ, 384 kommen durch den Überhangfilter dazu. Die zu dünnen Voxel sind **graue Grate**: 83 % haben einen
gefilterten Wert (vor der Projektion) zwischen 0,5 und 0,7, gegen 15 % beim übrigen Material; 33 % haben ξ < 0,9
gegen 4 %.

### Gemessen: Brücke

| Entwurf, Stufe | Meldung |
|---|---|
| AMG fertig und geglättet | Schicht 346, z = 69,30 mm, einseitig, Spanne 9,57 mm, 5,39 mm², mittlere Breite 0,56 mm, bei (112,5; 12,2) |
| MG fertig und geglättet | Schicht 346, z = 69,30 mm, einseitig, Spanne 9,64 mm, 5,37 mm², bei (112,5; 12,7) |
| AMG und MG roh | keine Meldung |
| 3 mm fertig | 2 × Schicht 1 (z = 0,30 mm), einseitig, 12,0 und 12,3 mm, Breite 0,26 und 0,29 mm, bei x ≈ 93–95, y = 1,8 und 21,8 |
| 3 mm roh | keine Meldung |

Ort (1 mm): eine **dünne Rippe** in der yz-Ebene bei x ≈ 113 mm, die vom Obergurt (z ≥ 72) nach unten hängt und
über die ganze Bauteilbreite von Seitenhaut zu Seitenhaut läuft (Lager bei z = 15 und 60, Kraftbohrung bei
x = 135 mm; Abstand zur nächsten Auswahl 17 mm). Skizze ξ im Schnitt y = 12,5 (Ziffer = Dichte·10):

    z 71,5 |9999981000000099990000000000199|
    z 70,5 |9999810000000008800000000000019|
    z 69,5 |9999810000000017000000000000008|   <- Unterkante der Rippe, ξ = 0,7
    z 68,5 |9999998100000370000000000000019|
            x 97,5 .................. x 127,5

Im Voxelentwurf ist die Unterkante (z = 69,5) an 16 Voxeln nicht im 45°-Bereich gestützt: y = 3,5–10,5 und
14,5–21,5; bei y ≈ 12 trägt ein grauer Stummel (ξ 0,2–0,7). Für den Brückenterm sind das **zwei Brücken von
je rund 9 mm** zwischen Seitenhaut und Stummel, also unter L = 10 mm zulässig. Im fertigen Netz ist der Stummel
in der Schicht darunter (z = 69,10) verschwunden; die Prüfung sieht **eine** Fläche von rund 19 mm Länge
(r = 9,57 mm, als Brücke 2r = 19,1 mm > 10, als Überhang 9,57 > 5 -- in beiden Lesarten beanstandet). Im
ungeglätteten Netz bleiben bei z = 69,10 einzelne Inseln stehen, die Stücke dazwischen fallen unter die
Aussiebung -- deshalb dort keine Meldung.

### Einordnung

- **Gemessen, Mindestdicke 1 mm: das Bauteil.** 90 % der beanstandeten Fläche liegen über Stellen, die schon im
  binarisierten Voxelentwurf zu dünn sind; der Voxelanteil (0,77 %) ist so groß wie der Netzanteil (0,71 %).
  Glättung und Boolean ändern den Anteil um +0,03 Prozentpunkte (roh 0,683 % → fertig 0,714 %). Der größere Teil
  entsteht schon durch Dichtefilter und Projektion (ρ 0,66 %), der Überhangfilter legt rund ein Drittel der
  dünnen Voxel dazu.
- **Gemessen, Mechanismus:** Die dünnen Stellen sind graue Grate (gefilterter Wert knapp über 0,5), die die
  Projektion mit β = 16 auf ein bis zwei Voxel Breite schärft. Der Kegelfilter mit R_xy = 5,12 mm begrenzt die
  Breite nur für eine isolierte **volle** Wand (Herleitung [A] im Konzept); für einen grauen Grat nicht. Das ist
  die bekannte Lücke von Filter + Projektion ohne robuste Formulierung.
- **Gemessen, Schwelle:** Bei 2,5 mm bleiben 0,47 % (zwei Drittel); 57 % der Fläche sind örtlich unter 2,5 mm
  dick. Die Messunsicherheit der Methode ist klein dagegen: Der Anteil schwankt zwischen den Stufen um
  ±0,03 Prozentpunkte, zwischen den Entwürfen um 0,004 Prozentpunkte. **Kein Rauschen an der Schwelle, ein echtes Merkmal.**
- **Gemessen, Prüfartefakt (klein):** 4 Schnitte der Schutzzonenplatte (x = 0–3 mm, z = 0,1 / 0,3 / 74,7 / 74,9)
  mit zusammen 234 mm² = 4,7 % der beanstandeten Fläche. Die Schutzzone ist dort 3 mm dick (Quader x = −3…3, die Hälfte außerhalb des Entwurfsraums), und der Entwurf
  legt an diesen Höhen kein Material daneben ([A], aus den gemessenen Breiten geschlossen); das Zonennetz
  (`fertigstellen.zonennetz`, Marching Cubes ohne Glättung) fast ihre Kanten um 0,5 mm an, die Breite folgt
  3 − 2·(0,5 − z): 2,19 mm bei z = 0,1, 2,57 mm bei z = 0,3 (gemessen 2,19 und 2,57). Der Boolean stellt die
  Kante nicht wieder her, weil er mit dem angefasten Zonenkörper schneidet.
- **Gemessen, 3-mm-Lauf: dort überwiegt die Nachbearbeitung.** Roh 0,15 %, fertig 1,11 %; 57 % der Fläche
  liegen örtlich bei 2,75–3 mm (die größten Stellen: Außenwand an y = 0 mit 2,91–2,92 mm, im Voxelentwurf eine
  Lage von 3 mm). Taubin und Boolean ziehen 3-mm-Wände knapp unter die Schwelle. Die beiden 3-mm-Brücken sind
  0,26–0,29 mm breite Säume an der Bettschicht (z = 0,3), nur in geglätteten Netzen: ebenfalls Nachbearbeitung.
  Der Satz vom 01.11. („im 3-mm-Lauf schon aufgetreten“) beschreibt also eine **andere** Ursache als bei 1 mm.
- **Gemessen, Brücke 1 mm: im Entwurf angelegt, durch die Nachbearbeitung sichtbar.** Die Rippe hängt im
  Voxelentwurf auf einem grauen Ein-Voxel-Stummel; nach der Voxelregel sind es zwei zulässige 9-mm-Brücken, nach
  dem Netz eine 19-mm-Brücke. Stabil in beiden Entwürfen (9,57 / 9,64 mm), Faktor 1,9 über der Grenze, also
  nicht an der Schwelle. Druckpraktisch ist die Lesart des Netzes die ehrlichere (ein grauer Stummel trägt
  nichts).
- **[A]:** Dass Taubin den Stummel entfernt, ist aus den Schnittskizzen geschlossen (roh: Inseln bei z = 69,1,
  geglättet: keine), nicht an Einzelknoten verfolgt.
- **[A]:** Die Klassen „Deckfläche / Unterseite / Wand“ beruhen auf dem Materialanteil 1 mm darüber und
  darunter (Schwelle 10 %); eine andere Schwelle verschiebt die Anteile.
- **Gilt nicht mehr unbesehen:** die M2-Aussage „R_xy = d_min/0,59 hält den Mindestdurchmesser mit Faktor 2,5
  ein“. An diesem Bauteil sind schon in ρ 0,66 % der Fläche dünner als d_min. Die Aussage galt für den damaligen
  Prüffall mit vollem Material, nicht für graue Grate.

### Vorschläge (nicht umgesetzt)

1. **Zonennetz ohne Fase** (Prüfung/Nachbearbeitung): geschützte Zonen als exakte Voxelquader oder direkt als
   CAD ∩ Auswahlkörper statt Marching Cubes auf dem Zonenfeld. Wirkung gemessen über die Stellen: −234 mm²,
   0,714 % → 0,680 % (AMG). Ändert das Urteil nicht, entfernt aber die vier Meldungen an der Bettschicht und der
   Oberkante einer vorgegebenen 3-mm-Wand.
2. **Keine Lockerung der Mindestdickenregel bei 1 mm.** Selbst 2,5 mm lässt 0,47 % stehen; eine Toleranz würde
   einen echten Befund verdecken. Für grobe Voxel ist eine Toleranz für die Taubin-Schrumpfung begründbar
   (3-mm-Wände auf 2,91 mm, also rund 0,1 mm); **die Wirkung von d_min − 0,1 mm ist nicht gemessen** --
   nächster Schritt dafür: `messe` mit `DICKEN_MM = (2.9, 3.0)` am 3-mm-Lauf (2 min).
3. **Ursache gehört in den Entwurf, nicht in die Prüfung:** robuste Formulierung (Konzept, „Mindestgröße“,
   Ausbau nach Fernández u. a. 2020) oder eine Mindestgrößenbedingung, die graue Grate erfasst. Für die Brücke:
   Anker im Brückenterm verlangen heute nur gestützte Dichte, keine Mindestgröße -- ein einzelnes graues Voxel
   reicht. Beides ist eine Konzeptfrage und bleibt beim Nutzer.

### Durchsicht

1. **Analyse.** Gemessen und angenommen siehe oben. Offen bleibt [A] Stummel/Taubin. Neu bewertet: der Satz vom
   01.11. zum 3-mm-Lauf (andere Ursache) und die M2-Aussage zur Filterbreite.
2. **Aufräumen.** Nichts im Produkt. Der Spike ist abgeschlossen; `kette` und `messe` bleiben für die
   Nachprüfung eines späteren Entwurfs (robuste Formulierung) brauchbar. Rohdaten im Scratchpad gehen verloren;
   die Zahlen stehen hier.
3. **Optimierung.** Keine (keine Laufzeitfrage berührt). Kosten zur Einordnung: `messe` 306 s je 1-mm-Entwurf
   (drei Netze, je rund 37 s Mindestdicke und 40–54 s Brücken), 108 s für den 3-mm-Lauf.
4. **Richtigkeit.** Nachbau gegen Produktfunktion verglichen (gleiche Zahl und Stellenzahl), STL- und
   Kettenreproduktion bitgleich, `ruff check` und `ruff format --check` für das Skript sauber. Keine Tests
   geändert, `python -m pytest` nicht neu gelaufen (Produktcode unverändert). Durchsicht gegen das Konzept: Die
   Prüfung setzt die Konzeptregeln (Öffnung je Schicht, Brückenlänge L, halbe Länge einseitig) richtig um; die
   Abweichung liegt zwischen Voxelregel (Mitte zu Mitte, graue Anker) und Netzregel, nicht in einer der beiden.

## Mindestgröße: Vorschlag gegen graue Grate (Spike, 03.11.2026)

Anlass: Vorschlag 3 im Abschnitt davor (dünne Stellen und Brücke liegen im Entwurf). Skript
`spikes/mindestgroesse_vorschlag.py` (Unterbefehle `lauf`, `nachbewerten`, `gradient`, `kosten`, `tabelle`;
Interpreter `so`). Produktcode und Konzept unverändert; die Varianten sind Unterklassen von `Funktionale`
bzw. eigene Ketten im Prozess und laufen über die Produktschleife `optimize.schleife.optimiere`
(v0 über `fuehre_lauf_aus`). Rechenzeit insgesamt rund 65 min, nichts parallel.

### Warum Filter + Projektion die Dicke nicht begrenzt (Herleitung, nicht gemessen)

Die Konzeptherleitung („eine isolierte Wand der Breite b überlebt nur, wenn der gefilterte Wert in ihrer
Mitte mindestens 0,5 beträgt“, b ≥ 0,59 R) begrenzt die Breite der **Entwurfsvariablen** x. Gedruckt wird
aber die projizierte Dichte, und deren Breite ist die Breite der Menge {ρ̃ ≥ η}. Liegt der Gipfel von ρ̃
knapp über η, ist diese Menge beliebig schmal -- genau das sind die grauen Grate. Das gilt für jedes η und
jedes β; es ist die bekannte Lücke, die die robuste Formulierung schließt (Wang, Lazarov, Sigmund 2011;
Fernández u. a. 2020). Die [A]-Aussage im Konzept ist damit nicht falsch gerechnet, sondern auf die falsche
Größe bezogen.

### Quellenstand

- **Fernández u. a. 2020**, arXiv 2003.00263v1 (29.02.2020; CMAME 2020, DOI 10.1016/j.cma.2020.113157),
  gelesen am 03.11.2026 über die HTML-Fassung, **nur die ersten 100.000 von 192.345 Zeichen**: allgemein
  min max(c_ero, c_int, c_dil) (Gl. 10); für Nachgiebigkeit nur c_ero (Gl. 14, „the eroded design is always
  the one with the largest compliance“), Volumen nur am dilatierten Entwurf, Schranke alle 10 Iterationen
  V*_dil = V*_int · V_dil / V_int (Gl. 13); Schwellen 0,75 / 0,5 / 0,25; r_fil = 2 r_min,Solid^int;
  β ab 1,5 mal 1,5 bis 38; p 1 → 3 in 0,25-Schritten alle 40 Iterationen. Kosten werden nur qualitativ
  genannt (Zustandslösungen für int und dil entfallen). Höchstgröße und Mindestabstand (lokale
  Volumenbedingungen) nicht betrachtet; das Konzept verlangt sie nicht.
- **Zhou, Lazarov, Wang, Sigmund 2015** (CMAME 293, 266-282): Formel nur **sekundär** gelesen, aus der
  Wiedergabe in arXiv 2507.16108 (Gl. 7-12, Tabelle 1): g_s = (1/N) Σ ρ̂ · exp(−c|∇ρ̃|²) · min(ρ̃ − η_e, 0)²
  ≤ ε, für den Kegelfilter c = 64 R², ε = 1e-8, η_e(l/R) nach Qian und Sigmund 2013; dort erst bei β → ∞
  zugeschaltet. Dieselbe Quelle nennt als Schwächen: Wirkung lässt mit der Binarisierung nach, mehrere
  heuristische Parameter.
- Eigene Folgerung (Beweis, kein [A]): c fällt in jeder Dichte (dc/dρ_e = −u_eᵀ ∂K_e u_e ≤ 0), Projektion
  ist monoton fallend in η, der Überhangfilter monoton steigend in der Eingabe (Konzept); also
  ρ_ero ≤ ρ_int ≤ ρ_dil elementweise und c_ero = max. **Die volle Formulierung mit drei FE-Lösungen ist für
  die Nachgiebigkeit identisch mit der reduzierten** und wurde nicht gerechnet. Mit Festigkeitsbedingung
  gilt das nicht (G ist nicht monoton).

### Messung, 2 mm (78 × 15 × 40, 31.764 aktive), 150 Iterationen, ohne Festigkeitsbedingung

Varianten: **v0** Produkt; **b1** reduziert robust (c am erodierten, V am dilatierten Entwurf, Gl. 13 und
14), R_xy = d_min/0,59 = 5,12 mm; **b2** wie b1 mit R_xy = d_min = 3 mm (Fernández-Regel); **c** Zhou-
Bedingung als zweite MMA-Zeile ab Iteration 100, η_e = 0,586 (Qian/Sigmund für l = 3 mm, R = 5,12), c = 64 R²,
ε = 1e-8 (v0 hat 9,5e-7); **c2** wie c mit η_e = 0,75; **c3** wie c2 mit c = 64 h²; **d1** η = 0,6;
**d2** β bis 32. Bewertung je Entwurf am mittleren Entwurf (η = 0,5 bzw. 0,6) mit β der letzten Iteration:
c der Kette und des binarisierten Felds (scharfe Lösung, p = 3), Produktschwelle aus `fertiges_netz`
(Bisektion), Voxelöffnung wie `spikes/beanstandungen.py`, Netzprüfung `finde_duenne_stellen` und
`pruefe_bruecken` am Produktnetz.

| Var. | c Kette | c binär | V ξ | grau ρ̄ | Voxel ρ̄ < 3 | Voxel ξ < 3 | Voxel ξ < 2,5 | dünn: ρ̃ 0,5-0,7 | Netz < 3 mm / Stellen | Brücken | s/It |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v0 | 8,3934 | 8,4592 | 0,5000 | 0,024 | 1,219 % | 1,223 % | 1,166 % | 79 % | 1,020 % / 293 | 2 | 1,87 |
| **b1** | 8,9071 | **8,5813** | 0,5002 | 0,051 | 0,579 % | **0,551 %** | 0,416 % | 52 % | **0,088 % / 51** | **0** | 2,51 |
| b2 | 8,5463 | 8,6041 | 0,4999 | 0,009 | 1,348 % | 1,357 % | 1,296 % | 18 % | 1,201 % / 404 | 1 | 2,42 |
| c | 8,3916 | 8,4557 | 0,5000 | 0,022 | 1,305 % | 1,251 % | 1,182 % | 76 % | 1,001 % / 342 | 1 | 1,88 |
| c2 | 8,4324 | 8,4696 | 0,5000 | 0,028 | 1,377 % | 1,295 % | 1,224 % | 68 % | 1,063 % / 368 | 1 | 1,90 |
| c3 | 8,3534 | 8,4187 | **0,5140** | 0,023 | 0,621 % | 0,643 % | 0,577 % | 33 % | 0,489 % / 168 | 0 | 1,91 |
| d1 | 8,3883 | 8,4221 | 0,5000 | 0,025 | 1,269 % | 1,287 % | 1,216 % | 25 % | 1,047 % / 310 | 1 | 1,89 |
| d2 | 8,3425 | 8,4501 | 0,4999 | 0,005 | 1,151 % | 1,138 % | 1,089 % | 86 % | 1,039 % / 293 | 3 | 1,90 |

- **Der Befund vom 1-mm-Lauf ist bei 2 mm derselbe:** v0 1,22 % Voxel / 1,02 % Netz, 79 % der dünnen Voxel
  mit ρ̃ 0,5-0,7 gegen 20 % des übrigen Materials, 2 Brückenmeldungen. Der grobe Maßstab taugt also für den
  Vergleich.
- **b1 wirkt:** Netzanteil 1,020 % → 0,088 % (−91 %), Stellen 293 → 51, Brücken 2 → 0; Voxelanteil halbiert.
  Kosten: c binär +1,4 %, c der Kette +6,1 % (Grauanteil 5,1 % statt 2,4 %: β = 16 reicht der robusten Kette
  nicht, Fernández fährt bis 38). Zeit je Iteration +34 % (zwei weitere Überhangketten und die mittlere
  Kette vorwärts in jeder Iteration).
- **b2 wirkt nicht:** R = 3 mm sind 1,5 Voxel; ein Ein-Voxel-Steg (2 mm) hat dort schon einen erodierten
  Kern. Die Regel r_fil = d_min setzt R ≫ h voraus. Bei 1 mm wären es 3 Voxel; ob das reicht, ist [A].
- **c und c2 wirken nicht**, obwohl die Bedingung erfüllt ist (g von 9,5e-7 auf 1e-8 bzw. 2e-8): Die dünnen
  Voxel haben ρ̃ 0,586-0,75 (c: 73 %, c2: 75 % der dünnen ξ-Voxel) und liegen nicht an Stellen mit
  ∇ρ̃ ≈ 0; der Faktor exp(−64 R²|∇ρ̃|²) blendet sie aus (Auswertung `duenn_analyse.py` im Scratchpad).
  Bei c ist η_e = 0,586 zudem schon erfüllt -- die Kontinuumsbeziehung η_e(l/R) trennt bei 2,5 Voxeln je
  Radius nicht zwischen ein und zwei Voxeln Breite. **c3** (c = 64 h²) halbiert den Anteil, verletzt aber
  das Volumen um +2,8 % (g bleibt bei 7,7e-6, unerfüllbar), und MMA braucht in c2/c3 bis 400 Teilschritte
  (Iteration bis 7 s). Nicht vergleichbar und nicht ohne Abstimmung von ε, c und Einschaltpunkt brauchbar.
- **d1, d2 wirken nicht** (1,04-1,05 % Netz), wie die Herleitung oben erwartet: Mit η = 0,6 wandern die Grate
  nach ρ̃ 0,6-0,75 (Anteil 0,5-0,7 fällt auf 25 %, die Dicke bleibt), β = 32 schärft sie nur.
- Gradiententest der Spike-Teile (2 mm, zufälliges x, β = 8, scharfe Lösung, je 3 Richtungen, zentrale
  Differenzen h = 1e-4): b1 c_ero relativ 2,9e-6 bis 8,2e-6, V_dil 1,6e-8 bis 2,4e-8; Zhou-Bedingung
  3e-11 bis 3e-10. Die c-Schleife weicht vor dem Einschalten leicht von v0 ab (c bei Iteration 50 9,3237
  gegen 9,3265), weil MMA mit einer zweiten (leeren) Bedingungszeile ein anderes Teilproblem löst.

### Kosten bei 1 mm (gemessen am Zustand `amg_150_frisch`, Iteration 150, β = 16, 270.525 aktive)

| Posten | s |
|---|---:|
| Dichtefilter vorwärts / rückwärts | 0,044 / 0,044 |
| Projektion vorwärts + rückwärts | 0,012 |
| Überhangfilter vorwärts | 1,91 |
| Überhangfilter backward_many mit 1 / 2 / 3 Adjungierten | 6,20 / 6,53 / 6,86 |
| Zhou-Bedingung vorwärts + rückwärts (inkl. Filter) | 0,08 |

Mediane aus 2 bis 3 Wiederholungen. Der Überhang-Rückweg ist zu 90 % adjungiertenunabhängig (5,9 s);
**jede weitere Kette durch den Überhangfilter kostet also rund 1,9 + 6,2 = 8,1 s**, unabhängig davon, wie
wenig an ihr hängt.

| Variante | FE-Lösungen je It. | Filterungen | Überhangketten | Zusatz je Iteration (1 mm, Basis ≈ 22 s) | Gradientenkette |
|---|---:|---:|---:|---|---|
| A voll robust | 3 (+2 Adj. je Festigkeit) | 1 (geteilt) | 3 | +2 × 3,5 s FE + 2 × 8,1 s ≈ **+23 s** (ohne Festigkeit), ×2 | neue Stufe „Dreifachprojektion“, max-Aggregation, 3 Funktionale |
| **B reduziert robust** | **1** | 1 (geteilt) | 2 (+ mittlere nur vorwärts alle 10 It.) | +8,1 s + 0,2 s ≈ **+8,3 s (+38 %)**, +21 min je 150 It. [A: Basis aus dem Auftrag] | Projektion × 3 mit gekoppeltem β; c an ero, V an dil; V*_dil im Checkpoint |
| C Zhou-Bedingung | 1 | +1 rückwärts | 1 | +0,08 s (+0,4 %) | eine Funktion forward/backward, zweite MMA-Zeile |
| D η / β | 1 | 0 | 1 | 0 | keine |

### Brückenanker (Frage 3)

Heute: Anker = smin(ρ, Stütz). Vorschlag: **Anker = smin(ρ_a, Stütz) mit ρ_a = H_{η_a}(ρ̃)**, also ein
erodiertes Feld nur für die Ankerrolle; Stütz, Spanne und das äußere smin bleiben an ρ. Ein grauer Stummel
(ρ̃ < η_a) verankert dann nicht mehr.

- **Gemessen (nur vorwärts, eingefrorener 1-mm-Entwurf, Unterklasse von `Ueberhangfilter`):** η_a = 0,5 gibt
  ξ bitgleich zum Produkt (Differenz 0 -- Probe der Unterklasse). η_a = 0,586: 490 der 134.177 Materialvoxel
  (0,37 %) verlieren mehr als 0,5 gedruckte Dichte, Summe ξ −0,56 %; die Rippenunterkante (z = 69,5,
  x 110,5-114,5, alle y) fällt im Mittel von ξ = 0,19 auf 0,12. η_a = 0,75: 2.461 Voxel (1,8 %), −2,2 %,
  Rippe 0,09. Laufzeit vorwärts unverändert (1,88-1,91 s). Was der Optimierer danach daraus macht, ist
  **nicht gemessen** [A].
- **Gradient (Skizze):** Die Stufe bekommt einen zweiten Eingang (ρ, ρ_a), z. B. als Vektor der Länge 2n aus
  einer Doppelprojektion. In `_bruecken_rueckwaerts` läuft `nach_anker` statt nach `ziel_x` (über
  ½(1 − r_a/√(r_a² + ε)) mit r_a = ρ − Stütz) in ein eigenes Ziel für ρ_a mit r_a = ρ_a − Stütz; der Weg nach
  Stütz bleibt. Keine neuen Kandidaten, keine neuen Potenzen: Zusatz ein Feld je Schicht, geschätzt unter
  1 % der 6,9 s [A]. Pflichttest neben dem Gradiententest: Mit η_a = η muss die Stufe bitgleich zum heutigen
  Filter bleiben (vorwärts hier gemessen).
- **In B ist das schon halb erledigt:** Die erodierte Kette läuft selbst durch den Überhangfilter, ihre Anker
  sind erodiert, und an ihr hängt die Nachgiebigkeit. b1 hat keine Brückenmeldung mehr (v0: 2). Der
  zusätzliche Anker im mittleren Entwurf wäre dann nur noch eine Absicherung für das gedruckte Teil.

### Empfehlung

1. **B (reduzierte robuste Formulierung) umsetzen**, nicht A: gleiche Wirkung bei einer FE-Lösung (Beweis
   oben), gemessen −91 % Netzanteil und 0 Brücken bei +1,4 % Nachgiebigkeit (binär). C und D sind gemessen
   wirkungslos bzw. unzuverlässig.
2. Vorher als Spike bei 1 mm entscheiden (nicht 150 Iterationen, sondern über `stufen.py` oder einen
   Fortsetzungslauf; Freigabe nötig): R_xy (5,12 mm wie heute oder kleiner Richtung d_min, b2 zeigt die
   Grenze R/h), Schwellen (0,75/0,25 oder η_e aus Qian/Sigmund), β-Ende (16 lässt 5 % Grau, Fernández 38).
3. Reihenfolge, Tests zuerst: (a) Eigenschaftstest ρ_ero ≤ ρ_int ≤ ρ_dil und c_ero ≥ c_int; (b) Stufe
   „robuste Projektion“ mit geteiltem Filter und gekoppeltem β, forward/backward/Gradiententest;
   (c) Funktionale: c an ero, V an dil, Gl. 13 alle 10 Iterationen, V*_dil in Checkpoint und Stufenwechsel
   (sonst ist die Fortsetzung nicht bitgenau); Protokoll c_ero und c_int getrennt; (d) Festigkeit: an welchem
   Entwurf (Vorschlag ero, [A]); (e) optional Anker aus ρ_ero im mittleren Entwurf mit Bitgleichheitstest;
   (f) Konzept: „Mindestgröße“ (Ausbau wird Standard), [A]-Herleitung berichtigen, Dichtekette, Volumen.
   Aufwand geschätzt 2 bis 3 Arbeitstage ohne den 1-mm-Abgleich [A].

### Durchsicht

1. **Analyse.** Gemessen: alle Tabellenwerte (2 mm, ein Lauf je Variante, deterministisch), 1-mm-Kosten,
   Ankerwirkung vorwärts, Gradiententests. Bewiesen: c_ero = max für Nachgiebigkeit. Angenommen [A]:
   Übertragbarkeit von 2 mm auf 1 mm (insbesondere b2 und die Zhou-Parameter), Basis 22 s je Iteration und
   3,5 s je FE-Lösung (aus dem Auftrag, nicht neu gemessen), Wirkung der Festigkeitsbedingung (alle Läufe ohne),
   Ankerwirkung nach Neuoptimierung. Zhou nur sekundär gelesen, Fernández nur zur Hälfte. Gilt nicht mehr
   unbesehen: die Konzeptherleitung R_xy = d_min/0,59 als Mindestgrößengarantie (sie begrenzt x, nicht ρ̄).
2. **Aufräumen.** Nichts im Produkt. Der Spike bleibt für den 1-mm-Abgleich (`lauf --voxel 1`, `kosten`);
   Rohdaten und `duenn_analyse.py`/`zhou_eps.py` im Scratchpad gehen verloren, die Zahlen stehen hier.
3. **Optimierung.** Keine.
4. **Richtigkeit.** `ruff check` und `ruff format --check` für das Skript sauber; Gradiententests der
   Spike-Teile siehe oben; Unterklasse des Überhangfilters gegen das Produkt bitgleich bei η_a = 0,5.
   `python -m pytest` nicht gelaufen (Produktcode unverändert). Durchsicht gegen die Quellen: Gl. 13/14 von
   Fernández wie gelesen umgesetzt; der Zhou-Indikator nur xy-Gradient (eigene Wahl, weil d_min in xy gilt).

## Feinste Voxelgröße der Optimierung (Messung, 03.11.2026)

Frage: Wie fein kann die Optimierung auf diesem Rechner rechnen (24 GB RAM, Windows)? Gemessen am Beispielbauteil
(`Test 1.step`, Konfiguration des 1-mm-Laufs, nur `voxelgroesse_mm` ersetzt). Spike `spikes/feinste_voxel.py`,
Umgebung `so`. Er rechnet den Produktpfad `fuehre_lauf_aus` mit den Argumenten von `projekt.rechne_projekt`
(Festigkeitsbedingung, Warmstart, Suchtoleranz und Löser auf den Voreinstellungen, also Mehrgitter), Messpunkte aus
`iteration_profil.py`. Je Voxelkante ein eigener Prozess, nacheinander, Rechner sonst ruhig. Ein Elternprozess
fragt alle 0,5 s den Arbeitssatz des Kindes und den belegten Systemspeicher ab (psutil) und beendet das Kind bei
Arbeitssatz > 21 GB oder System > 22 GB. Die Speicherspitze ist `PeakWorkingSetSize` des Prozesses
(GetProcessMemoryInfo über psutil `peak_wset`), nicht die Summe der gezählten Felder. **Vor jedem Lauf waren
schon 7,8 bis 8,3 GB des Systems belegt** (andere Programme). Der Prozess hatte also nur rund 14 GB bis zur
Abbruchgrenze.

### Ergebnis im Produktpfad

| h [mm] | Elemente | Freiheitsgrade | Aufbau [s] | Iteration [s] | Speicherspitze [GB] | Rückfälle | Ausgang |
|---:|---:|---:|---:|---:|---:|---:|---|
| 1,0 | 318.087 | 1.009.008 | 3,8 + 36,6 | 23,7 / 20,8 | **14,18** (System 21,3 bis 21,8) | 0 | läuft, knapp |
| 0,9 | 438.600 | 1.383.561 | 4,2 + – | – | > 14,26 | – | abgebrochen beim Aufbau des Operators, System 22,49 GB |
| 0,8 | 623.424 | 1.955.520 | 5,2 + – | – | > 14,59 | – | abgebrochen beim Aufbau des Operators, System 22,47 GB |

Aufbau = Konfiguration und Aufgabe (Voxelisierung) + alles vor der ersten Iteration in `fuehre_lauf_aus`
(davon Operator 17,9 s). Iteration = erste / Mittel der Iterationen 2 bis 4 (Warmstart wie im Produkt).
Mehrgitter-Aufbau bei 1 mm: Struktur 2,0 s einmalig, Hierarchie 2,7 s je Iteration; CG-Schritte Zustand 7/6/6/6,
Adjungierte 5/5/4/4; 0 Rückfälle auf AMG.

**Die Engstelle ist eine einmalige Speicherspitze im Aufbau des Operators.** `pym.AssembleGeneral(...,
reuse_sparsity=True)` (pyMOTO 2.0.1, `modules/assembly.py`, Methode „manual“) baut das Nichtnullmuster über
Felder der Form (ndof, 192) und (nel·24, 24) in int64; davon leben etwa sieben zugleich. Bei 1 mm: Spitze
14,18 GB während des Operators, danach Arbeitssatz 2,45 GB. Die Iterationen selbst brauchen weit weniger.

### Hinter der Engstelle (nur im Spike-Prozess, kein Produktcode)

Um zu sehen, was danach kommt, hat der Spike zwei Schalter, die nur im eigenen Prozess wirken:

- `--schlank`: `pym.AssembleGeneral` wird für den Operator durch eine Fassung ersetzt, die **dieselben** Felder
  `indices`, `indptr`, `datamap`, `bcadd` geschlossen aus der Gitterstruktur rechnet, blockweise. `__call__` je
  Iteration bleibt der von pyMOTO. Geprüft: `--pruefe` an fünf Gittern (1×1×1 bis 12×9×8, mit und ohne Lager),
  alle Felder und die Matrix `np.array_equal`; Nachgiebigkeit der Iterationen bei 2 mm (3 Iterationen) und 1 mm
  (4 Iterationen) bitgleich zum Original.
- `--gc`: nach jeder Iteration `gc.collect()`. Ohne ihn wächst die Spitze in den Iterationen sägezahnförmig um
  etwa 1,2 GB je Iteration (1 mm, 12 Iterationen: 6,0 → 7,2 → 8,4 → 9,5 GB, dann zurück auf 6,0), bis der
  Garbage Collector der Python-Generation 2 läuft. Das spricht für Referenzzyklen, die große Felder festhalten
  (**Ursache nicht gesucht** [A]).

| h [mm] | Variante | Iteration [s] (1. / Mittel ab 2.) | Speicherspitze [GB] | Spitze wo | Ausgang |
|---:|---|---:|---:|---|---|
| 1,0 | schlank | 23,6 / 20,8 | 8,65 nach 4, 9,84 nach 12 Iterationen | Iterationen (Sägezahn) | läuft |
| 1,0 | schlank + gc | 23,8 / 20,5 (n = 7) | **5,16**, ab Iteration 2 gleich | Iterationen | läuft |
| 0,8 | schlank | 53,6 / 48,3 | > 14,0 | Iteration 3 (Sägezahn) | abgebrochen, System 22,03 GB |
| 0,8 | schlank + gc | 53,9 / 47,8 | **9,74** | Iterationen; Struktur 8,96 | läuft, System max. 17,8 GB |
| 0,6 | schlank + gc | – | > 15,29 | Mehrgitter-Struktur nach dem Operator (Operator allein 10,6 GB Spitze, 9,7 GB danach) | abgebrochen, System 23,33 GB |

0,6 mm hat 1.413.764 Elemente und 4.389.120 Freiheitsgrade. 0,5 mm wurde nicht gerechnet, weil 0,6 mm schon mit
beiden Schaltern nicht passt. Der Aufbau bei 0,8 mm (schlank + gc): Aufgabe 4,3 s, vor der Schleife 60,2 s
(Operator 15,1 s, Struktur 3,8 s). Kein Rückfall auf AMG in allen Läufen.

Posten je Iteration (Iteration 4, Sekunden):

| Posten | 1 mm | 0,8 mm | Verhältnis (Elemente 1,96) |
|---|---:|---:|---:|
| Kette rückwärts (davon Brücke/Überhang) | 7,06 (6,91) | 19,07 (18,63) | 2,70 |
| Kette vorwärts | 2,12 | 5,40 | 2,55 |
| Mehrgitter-Hierarchie | 2,67 | 4,91 | 1,84 |
| Lösen Zustand (CG-Schritte) | 3,42 (6) | 6,64 (6) | 1,94 |
| Lösen Adjungierte (CG-Schritte) | 2,38 (4) | 4,55 (4) | 1,91 |
| Festigkeit gesamt | 2,76 | 5,31 | 1,92 |
| FE-Zusammenbau | 1,08 | 2,08 | 1,93 |
| MMA | 1,40 | 3,04 | 2,17 |
| Dichtefilter vorwärts + rückwärts | 0,17 | 0,52 | 3,1 |

Der Überhangfilter (Brücken) wächst schneller als die Elementzahl; Löser, FE und Festigkeit wachsen linear.

### Hochrechnung aus 1 mm gegen Messung

Hochrechnung vorab: Elementzahl ~ h⁻³, Speicher und Zeit proportional zur Elementzahl.

| h [mm] | Elemente hochgerechnet / gemessen | Spitze Produkt hochgerechnet / gemessen [GB] | Spitze schlank + gc hochgerechnet / gemessen [GB] | Iteration hochgerechnet / gemessen [s] |
|---:|---:|---:|---:|---:|
| 0,9 | 436.333 / 438.600 | 19,5 / Abbruch bei 14,3 | 7,1 / – | 28,7 / – |
| 0,8 | 621.264 / 623.424 | 27,7 / Abbruch bei 14,6 | 10,1 / **9,74** | 40,6 / **47,8** (+18 %) |
| 0,6 | 1.472.625 / 1.413.764 | 65,6 / – | 23,9 / Abbruch bei 15,3 | 96 / – |
| 0,5 | 2.544.696 / – | 113 / – | 41 / – | 166 / – |

- Elementzahl stimmt auf 1 bis 4 % (Rundung der Gitterabmessungen).
- Speicher: Die proportionale Hochrechnung trifft 0,8 mm schlank + gc auf 4 %. Im Produktpfad liegt die Spitze
  nach der Hochrechnung schon bei 0,9 mm über dem physischen Speicher (19,5 GB zu den 8 GB Grundlast).
- Zeit: 0,8 mm kostet 18 % mehr als proportional, fast ganz durch den Überhangfilter (Faktor 2,7 statt 1,96).
  Mit dem bei 0,8 mm gemessenen Exponenten (t ~ nel^1,24) wären es bei 0,6 mm etwa 131 s und bei 0,5 mm
  etwa 270 s je Iteration (Hochrechnung).

### Ganzer Lauf (150 Iterationen, Hochrechnung)

- 1 mm im Produkt: 40 s Aufbau + 150 × 20,8 s ≈ 53 min. Der Arbeitsstand misst späte Iterationen um 20 bis
  30 % teurer als frühe (Restprofil 22,8 → 27,1 s), also eher 60 bis 65 min.
- 0,8 mm nur mit beiden Spike-Schaltern: 64 s Aufbau + 150 × 47,8 s ≈ 2,0 h, mit späten Iterationen
  2,3 bis 2,6 h. Im Produkt läuft 0,8 mm nicht.

### Harte Grenzen im Code (gelesen, nicht gemessen)

- Indizes: Nichtnullmuster des Operators (pyMOTO `intT = int`, unter NumPy 2.5 int64), `Muster` und
  `elementfreiheitsgrade` in `fem/mehrgitter.py` (ausdrücklich int64; Schlüssel `zeile·ndof + spalte` < ndof²
  passt in int64 bis über 10⁹ Freiheitsgrade), `FEOperator` (`gesperrte_dofs`, `dofzuordnung` int64). Kein int32
  im Optimierungspfad; int32 steht nur im Tetraederpfad (`tetoperator.py`, `ftetwild.py`).
- SciPy nimmt int32-Indizes, solange nnz < 2³¹. Die Matrix hat etwa 81 Einträge je Freiheitsgrad; die Grenze
  läge bei etwa 26 Mio. Freiheitsgraden (rund 0,34 mm an diesem Bauteil), und SciPy wechselt dort von selbst zu
  int64. Ob pyAMG (nur im Rückfall) mit int64-Indizes rechnet, ist nicht geprüft [A].
- `datamap` hat nel·576 Einträge (int64); über 2³¹ ab etwa 3,7 Mio. Elementen. Kein Zähler läuft vorher über.
- `KLEINSTE_KANTE_MM = 0,1` in `ui/qt/fenster.py` begrenzt nur den Schieber; die Konfiguration erlaubt jede
  positive Voxelgröße (`positive_zahl`). Nach oben warnt sie bei h > d_min/3 (hier 1 mm).
- **Ergebnis: Der Speicher schlägt lange vor jeder Indexgrenze zu.**

### Gemessen und angenommen

Gemessen: alle Zeiten, Elementzahlen und Spitzen der Tabellen (je Variante ein Lauf, 4 Iterationen, bei 1 mm
zusätzlich 8 und 12); Abbruchstelle und Systemlast bei 0,9, 0,8 und 0,6 mm; Bitgleichheit der schlanken Fassung
(kleine Gitter, 2 mm und 1 mm über die Nachgiebigkeit). [A]:

- Die Spitze hängt an der Grundlast des Rechners (hier 8 GB). Mit weniger Grundlast hätte 0,9 mm im Produkt
  nach der Hochrechnung trotzdem 19,5 GB Spitze und wäre knapp.
- Der Sägezahn wurde über 12 Iterationen gesehen (Höchstwert 9,5 bis 9,8 GB). Ob er über 150 Iterationen bei
  rund 10 GB bleibt, ist nicht gemessen; ebenso nicht, ob späte Iterationen (p = 3, β = 16) mehr Speicher brauchen.
- Ursache des Sägezahns: Referenzzyklen [A], nicht gesucht.
- 150-Iterationen-Zeiten sind Hochrechnungen aus den ersten 4 Iterationen.
- Die Abfrage alle 0,5 s kann kurze Spitzen des Arbeitssatzes verfehlen; maßgeblich ist `peak_wset`.
- Der Planer (`optimize/planer.py`) rechnet Speicher aus den gezählten Löserfeldern; die Aufbauspitze von
  pyMOTO zählt er nicht mit (gelesen, nicht nachgerechnet).

### Was daraus folgt (Vorschläge, nichts umgesetzt)

1. Nichtnullmuster des Operators ohne die pyMOTO-Spitze bauen (die geprüfte Fassung aus dem Spike oder `Muster`
   aus `fem/mehrgitter.py` blockweise): senkt die Spitze bei 1 mm von 14,2 auf etwa 9,8 GB, bitgleich.
2. Referenzzyklen der Iteration finden und brechen (oder `gc.collect()` je Iteration): senkt sie weiter auf
   5,2 GB, ohne Zeitverlust (20,5 gegen 20,8 s).
3. Mit beiden wird 0,8 mm möglich (9,7 GB). Für 0,6 mm reicht das nicht: Dort sind `datamap` (nel·576·8 Byte =
   6,5 GB) und der Wertevektor gleicher Größe je Zusammenbau, dazu der Aufbau der Mehrgitter-Struktur, schon zu
   groß. Dafür bräuchte es einen Zusammenbau ohne Feld je Elementeintrag (z. B. schablonenweise oder int32-Index).

### Durchsicht

1. **Analyse.** Neu ist nur ein Spike. Gemessen: Grenze im Produkt bei 1 mm, Engstelle Speicher im Aufbau des
   Operators (pyMOTO), zweite Engstelle Sägezahn durch nicht eingesammelte Zyklen, Zeit bei 0,8 mm +18 % über
   linear wegen des Überhangfilters. Nicht mehr unbesehen gültig: „~30 s je Iteration bei 1 mm“ (heute 20,8 s in
   den frühen Iterationen, mit Mehrgitter und Brücke D); „Speicherdruck kein Faktor (9 bis 13 GB frei)“ aus dem
   Restprofil gilt nur für die Iterationen, nicht für den Aufbau (dort 14,2 GB Spitze, System 21,8 GB).
2. **Aufräumen.** Der Spike nutzt die Messpunkte von `iteration_profil.py`, statt sie zu kopieren. Die schlanke
   Fassung steht nur im Spike. Rohdaten im Scratchpad gehen verloren, die Zahlen stehen hier.
3. **Optimierung.** Keine (Messauftrag). Die zwei Hebel oben sind gemessen, aber nicht umgesetzt.
4. **Richtigkeit.** `ruff check` und `ruff format --check` für den Spike sauber; schlanke Fassung gegen pyMOTO
   bitgleich (siehe oben). `python -m pytest` nicht gelaufen (Produktcode unverändert). Durchsicht gegen die
   Quelle: Speicherverhalten aus `pymoto/modules/assembly.py` gelesen und mit der Messung vereinbar
   (7 × 1,5 GB ≈ 10,6 GB plus Kleinteile bei 1 mm).

## Löser-Feinabstimmung (Messung, 03.11.2026)

Frage (Punkt 3 der Liste): Lohnt eine Feinabstimmung des Mehrgitters (`fem/mehrgitter.py`, Standard seit
03.11.2026), und wie viel? Erst gemessen, dann entschieden. Spike `spikes/loeser_feinabstimmung.py`, Umgebung `so`,
Rechner sonst ruhig (Ryzen 5 3600, 6 Kerne / 12 Threads). **Produktcode unverändert.**

Messweise: `mitschneiden` rechnet je Zustand eine Iteration über den Produktpfad (`fuehre_lauf_aus` mit
Festigkeitsbedingung, Standardlöser) und speichert vom ersten `MehrgitterLoeser` Matrix, Skalierung, Toleranz
(1e-4), Struktur und alle Systeme samt Warmstart. Ein Lastfall, also zwei Systeme je Iteration (Zustand,
Adjungierte der Festigkeit). `messen` baut auf diesen Systemen je Variante Hierarchie + alle Lösungen, wie eine
Iteration sie bezahlt; Reihenfolge je Wiederholung rotiert, erste Wiederholung verworfen, n = 6. Zustände:
früh = `mg/frueh_checkpoint` (Iteration 3, p 1, β 1), Mitte = `mg/mitte_checkpoint` (Iteration 60, p 3, β 4),
spät = `ergebnisse/amg_150_frisch_checkpoint` (Iteration 150, p 3, β 16). 1.009.008 Freiheitsgrade,
78.759.360 Nichtnullen.

### Schritt 1: Anteil des Lösers und Schranke (vor den Experimenten festgehalten)

Aus den Mitschnittläufen (je die erste Iteration nach der Fortsetzung, Produkt im Lauf gemessen):

| Zustand | Iteration [s] | Hierarchie [s] | Zustand [s] (CG) | Adjungierte [s] (CG) | Löser gesamt | Anteil |
|---|---:|---:|---:|---:|---:|---:|
| früh | 22,51 | 2,71 | 3,42 (6) | 2,34 (4) | 8,47 | 37,6 % |
| Mitte | 29,03 | 2,69 | 7,85 (14) | 3,45 (6) | 13,99 | 48,2 % |
| spät | 28,33 | 2,69 | 10,12 (18) | 1,25 (2) | 14,06 | 49,6 % |

**Schranke (Amdahl), vorab:** Halbierung der Lösezeit ohne Aufbau bringt 12,8 % (früh), 19,5 % (Mitte),
20,1 % (spät) der Iteration; Halbierung des Aufbaus 4,6 bis 6,0 %; der ganze Löser auf null 38 bis 50 %.
Die Schwelle für eine Produktänderung (3 % der Iteration) liegt bei 0,68 s (früh) bis 0,87 s (Mitte).
Folgerung vorab: Nur Maßnahmen, die die Lösezeit um mindestens 10 bis 15 % senken, kommen über die Schwelle.

**Zerlegung der Lösezeit** (instrumentierter V-Zyklus mit derselben Rechnung, Grad 3, Sekunden je Iteration):

| Posten | früh | Mitte | spät |
|---|---:|---:|---:|
| Glätter Stufe 0 (fein) | 3,47 | 6,91 | 6,97 |
| Residuum Stufe 0 im V-Zyklus | 0,62 | 1,23 | 1,24 |
| Glätter + Residuum Stufe 1 (140.400 FG) | 0,56 | 1,12 | 1,10 |
| Stufe 2 (20.160 FG) | 0,07 | 0,13 | 0,14 |
| Gröbste Stufe SuperLU (3.465 FG) | 0,02 | 0,05 | 0,05 |
| Restriktion + Prolongation | 0,11 | 0,21 | 0,21 |
| CG-Rest (äußeres Produkt, Vektoren, Residuumprüfung) | 0,95 | 1,65 | 1,69 |
| **Lösen gesamt** (V-Zyklen; CG Zustand/Adj.) | **5,79** (10; 6/4) | **11,31** (20; 14/6) | **11,40** (20; 18/2) |
| Aufbau: Galerkin | 1,54 | 1,42 | 1,43 |
| Aufbau: Lanczos (12 Schritte je Stufe) | 1,03 | 1,01 | 1,02 |
| Aufbau: Diagonalen / SuperLU / P^T | 0,16 / 0,06 / 0,02 | 0,19 / 0,08 / 0,02 | 0,16 / 0,08 / 0,02 |

- **71 bis 72 % der Lösezeit sind Matrix-Vektor-Produkte der feinen Matrix im V-Zyklus** (Glätter + Residuum Stufe 0;
  6 Produkte je Zyklus bei Grad 3), weitere 15 bis 16 % der CG-Rest (ebenfalls vor allem feine Produkte). Ein feines
  Produkt kostet seriell 58,8 ± 0,6 ms (`spmv`, n = 20).
- **Hierarchie-Aufbau: Galerkin gegen Python-Verwaltung** (cProfile von `baue_hierarchie`, 7.511 Aufrufe): Die
  Zeit liegt in numerischen Kernen, die Python-Verwaltung ist unter 1 %. **Aber:** 0,78 s der 1,45 s Galerkin
  sind eine einzige `np.einsum("eia,eij,ejb->eab", …)` über die 2.578 Elemente mit gesperrten Freiheitsgraden
  (von 318.087). Ohne `optimize` rechnet einsum die Doppelsumme naiv; zwei Matrixprodukte kosten 0,012 s
  (gemessen, n = 5). Lanczos (1,02 s) sind 36 Matrix-Vektor-Produkte, davon 12 auf der feinen Stufe.

### Schritt 2: Maßnahmen (Spike-Zeiten = Hierarchie + beide Lösungen, Mittel ± Std, n = 6)

Kriterien vorab (für float32 vorgegeben, hier für alle nicht bitgleichen Varianten angelegt): gleiche
Endgenauigkeit (echtes Residuum ≤ 10 · 1e-4, wie im Produkt geprüft), CG-Schritte je System höchstens +1,
b·u je System Abweichung < 1e-6 relativ, keine Rückfälle auf AMG. Prozent „der Iteration“ beziehen sich auf die
Iterationszeit der Tabelle oben.

| Variante | früh [s] | Mitte [s] | spät [s] | CG (früh / Mitte / spät) | max. Abw. b·u | Kriterien | Gewinn je Iteration |
|---|---:|---:|---:|---|---:|---|---|
| g3 Produkt (Durchgang a) | 8,542 ± 0,177 | 14,095 ± 0,135 | 14,020 ± 0,081 | 6/4 · 14/6 · 18/2 | – | – | – |
| g2 Grad 2 | 8,138 ± 0,067 | 12,898 ± 0,096 | 12,441 ± 0,033 | 7/6 · 18/7 · 22/2 | 4,1e-7 | **verfehlt** (CG bis +4) | 0,40 / 1,20 / 1,58 s = 1,8 / 4,1 / 5,6 % |
| f32 V-Zyklus float32 | 8,008 ± 0,087 | 12,827 ± 0,085 | 12,770 ± 0,028 | gleich | 6,2e-11 | erfüllt | 0,53 / 1,27 / 1,25 s = 2,4 / 4,4 / 4,4 % |
| f32g2 | 7,725 ± 0,049 | 11,953 ± 0,132 | 11,536 ± 0,049 | wie g2 | 4,1e-7 | verfehlt (CG) | 0,82 / 2,14 / 2,48 s = 3,6 / 7,4 / 8,8 % |
| g3 Produkt (Durchgang b) | 8,423 ± 0,031 | 13,954 ± 0,030 | 14,011 ± 0,063 | wie oben | – | – | – |
| thr Threads (4), bitgleich | 6,613 ± 0,024 | 10,172 ± 0,156 | 10,098 ± 0,045 | gleich | 0 | **bitgleich** | 1,81 / 3,78 / 3,91 s = 8,0 / 13,0 / 13,8 % |
| f32thr float32 + Threads | 5,679 ± 0,018 | 8,117 ± 0,026 | 8,218 ± 0,185 | gleich | 6,2e-11 | erfüllt | 2,74 / 5,84 / 5,79 s = 12,2 / 20,1 / 20,4 % |
| g3 Produkt (Durchgang c) | 8,441 ± 0,023 | 13,963 ± 0,012 | 13,894 ± 0,047 | wie oben | – | – | – |
| mm Galerkin mit matmul | 7,733 ± 0,108 | 13,230 ± 0,080 | 13,156 ± 0,101 | gleich | 1,7e-15 | erfüllt (nicht bitgleich) | 0,71 / 0,73 / 0,74 s = 3,1 / 2,5 / 2,6 % |

Gewinne gegen das g3 desselben Durchgangs. Keine Variante fiel auf AMG zurück; alle Residuen unter 1e-4.

**a) Tschebyschow-Grad 2.** In allen drei Zuständen schneller als Grad 3, obwohl mehr CG-Schritte (jeder
Zyklus spart 2 der 6 feinen Produkte). Die Messung von Stufe 1 (Grad 2 schneller, 12,4 gegen 13,9 s) bestätigt
sich. Grad 3 war gewählt worden, weil nur er die damalige Abnahme „nicht mehr CG-Schritte als AMG (21)“ streng
erfüllte; spät braucht Grad 2 jetzt 22. Gegen die hier angelegten Kriterien (höchstens +1 Schritt) verfehlt
Grad 2 sie (früh Adjungierte 4 → 6, Mitte und spät Zustand +4). b·u weicht bis 4,1e-7 ab (unter 1e-6), die
Lösung ist also gleich genau, aber nicht ergebnisgleich im Sinn der Kriterien. **Nicht umgesetzt;** der Gewinn
(1,8 bis 5,6 %) hängt außerdem davon ab, ob die feinen Produkte teuer bleiben: Mit Threads (unten) sinkt der Preis
je Produkt, und der Vorteil von Grad 2 schrumpft (f32thr gegen f32g2 nicht gemessen).

**b) float32 im V-Zyklus** (alle Stufenmatrizen, Übertragungen und Diagonalen float32, gröbste Stufe SuperLU in
float64, äußeres CG und Residuumprüfung float64). Erfüllt alle Kriterien: gleiche Schrittzahlen, b·u bis 6,2e-11,
keine Rückfälle. Seriell aber nur 1,10x je Produkt (53,6 gegen 58,8 ms: die Indizes bleiben int32, je Nichtnull
8 statt 12 Byte), dazu 0,19 s Umwandlung je Iteration. Gewinn 2,4 % früh und 4,4 % Mitte/spät. **Nicht umgesetzt**
(CLAUDE.md verlangt float64; Abweichung nur als Vorschlag).

**c) Mehrere Kerne.** Heute rechnet der Löser auf einem Kern: scipy `csr_matvec` ist einkernig, NumPy-Vektoroperationen
ebenso; BLAS-Threads greifen nur in `gewichte @ m` und den kleinen Matrixprodukten des Aufbaus. scipy gibt beim
Matrix-Vektor-Produkt die GIL frei. Zeilenblöcke mit `concurrent.futures` (keine neue Abhängigkeit):

| Threads | float64 [ms] | Faktor | bitgleich | float32 [ms] | Faktor |
|---:|---:|---:|---|---:|---:|
| 1 | 58,8 ± 0,6 | 1,00 | – | 53,6 ± 0,5 | 1,10 |
| 2 | 35,7 ± 1,1 | 1,64 | ja | 30,2 | 1,94 |
| 3 | 32,4 ± 3,1 | 1,82 | ja | 22,0 | 2,67 |
| 4 | 33,4 ± 4,8 | 1,76 | ja | 23,5 | 2,50 |
| 6 | 33,0 ± 0,2 | 1,78 | ja | 22,6 | 2,61 |
| 12 | 36,8 ± 1,2 | 1,60 | ja | 24,6 | 2,39 |

Bandbreitengrenze bei etwa 1,8x (float64) bzw. 2,6x (float32), wie am 31.10. für pyAMG gemessen (83 ms seriell
damals, heute 58,8 ms). Der Unterschied zu damals: Der Mehrgitter-Glätter besteht nur aus Matrix-Vektor-Produkten
(Gauss-Seidel in pyAMG war seriell), darum wirkt die Parallelisierung hier auf rund 87 % der Lösezeit. Im
Löser (Variante thr: alle Stufen über 100.000 Zeilen und das äußere CG in 4 Threads, Blöcke als Ansichten)
**bitgleich** (`np.array_equal` der Lösungen geprüft, früh) und 8,0 bis 13,8 % der Iteration. Der Aufbau wird dabei um
0,27 bis 0,30 s teurer (Blöcke anlegen; Durchgang a mit kopierten Blöcken +0,7 s). Lanczos und Galerkin sind
nicht parallelisiert. Elementweise Galerkin-Rechnung mit Threads nicht gemessen: Nach der Zerlegung oben ist sie
nach dem Matmul-Ersatz (mm) noch etwa 0,7 s, die Schranke also klein. **Nicht im Produkt** (Auftrag: nur Messung am Spike).

**Zusatz mm (Galerkin der gesperrten Elemente mit matmul statt einsum).** −0,71 bis −0,74 s je Iteration
(Aufbau 2,70 → 1,95 s), CG gleich, b·u bis 1,7e-15, nicht bitgleich (Galerkin-Elemente bis 7,8e-16 relativ).
3,1 % früh, 2,5 bis 2,6 % Mitte/spät: **unter der Schwelle von 3 % für die meisten Iterationen, daher nicht umgesetzt.**

### Empfehlung (Vorschläge, nichts umgesetzt)

1. **Threads im Matrix-Vektor-Produkt** (bitgleich, 8 bis 14 % der Iteration, eine Änderung in `fem/mehrgitter.py`
   ohne neue Abhängigkeit). Offen und zu entscheiden: Threadzahl (3 bis 4 genügen, mehr bringt nichts), Lebensdauer
   des Pools, Zusammenspiel mit der GUI und mit dem Nachweis, Tests auf Bitgleichheit gegen den seriellen Weg.
2. **mm** (eine Zeile, −0,7 s, nicht bitgleich bei 1e-15): klein, aber fast kostenlos; nach Freigabe mit einem
   Toleranztest gegen das Sparse-Produkt (den gibt es schon, 1e-16) umsetzbar.
3. **float32 im V-Zyklus** erst zusammen mit Threads sinnvoll (f32thr gegen thr: weitere −0,93 bis −2,1 s, 4 bis 7 %);
   braucht eine begründete Ausnahme von „float64“ im Konzept. Vorher über einen ganzen Lauf prüfen (hier nur
   Einzelsysteme an drei Zuständen).
4. **Grad 2** nicht jetzt: verfehlt das CG-Kriterium, und der Vorteil hängt am Preis je Produkt; nach einer
   Entscheidung zu 1 und 3 neu messen.
5. Lanczos (1,0 s, davon 12 feine Produkte) ist der nächste Posten im Aufbau; nicht gemessen, was weniger Schritte
   oder ein Start mit λ_max der Vorgängeriteration kosten würden.

### Gemessen und angenommen

Gemessen: alle Zeiten, Schrittzahlen, Abweichungen und Faktoren der Tabellen; Bitgleichheit von thr (früh, beide
Systeme) und der Thread-Produkte (spät). [A]:

- Die Iterationszeiten der Schranke sind je eine Iteration (die erste nach der Fortsetzung, n = 1). Sie passen zum
  Restprofil (02.11.) und zur Messung der feinsten Voxelgröße (20,8 s früh).
- Die Gewinne gelten für Einzelsysteme an drei Zuständen. Ob nicht bitgleiche Varianten (g2, f32, mm) über einen
  ganzen Lauf denselben Entwurf und dieselben Schrittzahlen ergeben, ist nicht gemessen.
- Threads: gemessen mit sonst ruhigem Rechner. Läuft nebenher etwas Speicherlastiges (GUI, Nachweis), ist der Gewinn
  kleiner; nicht gemessen.
- Ein Lastfall; mit mehreren Lastfällen wächst der Löseranteil und damit jeder Gewinn (nicht gemessen).

### Durchsicht

1. **Analyse.** Neu ist nur ein Spike. Der Löser macht 38 bis 50 % einer 1-mm-Iteration aus, davon fast alles
   Matrix-Vektor-Produkte der feinen Matrix. Frühere Befunde, die nicht mehr unbesehen gelten: „Mehrkern für den
   Löser: kein großer Hebel“ (31.10.2026) galt für pyAMG mit seriellem Gauss-Seidel; für das Mehrgitter sind es
   8 bis 14 % der Iteration, bitgleich. Der Kommentar bei `TSCHEBYSCHOW_GRAD` (Grad 3 wegen der AMG-Abnahme) ist
   weiter richtig, aber Grad 2 ist an allen drei heutigen Zuständen schneller. In der Hebeltabelle des Restprofils
   („Galerkin: Puffer wiederverwenden −0,3 bis −0,5 s“) liegt der eigentliche Posten woanders: die naive einsum
   über die gesperrten Elemente (0,78 s).
2. **Aufräumen.** Der Spike enthält alle Varianten an einer Stelle; die Mitschnitte (je etwa 1 GB) liegen im
   Scratchpad und gehen verloren, die Zahlen stehen hier. `spmv_threads.py` und `amg_float32.py` (31.10.) bleiben als
   Messung zum pyAMG-Stand; die neue Messung ersetzt sie für das Mehrgitter.
3. **Optimierung.** Keine im Produkt. Gemessene Vorher-Nachher-Zahlen siehe Tabelle; keine Maßnahme ist zugleich
   bitgleich, im Auftrag fürs Produkt zugelassen und über 3 %: thr ist bitgleich, aber laut Auftrag nur Spike; mm ist
   ergebnisgleich, liegt aber in Mitte/spät unter 3 %.
4. **Richtigkeit.** `ruff check` und `ruff format --check` für den Spike sauber. `python -m pytest` nicht gelaufen
   (Produktcode unverändert). Durchsicht gegen die Quelle: Der float32-V-Zyklus ist bis auf Rundung symmetrisch;
   als Vorkonditionierer eines float64-CG reicht das, solange r·z positiv bleibt (geprüft durch die Abbruchregel
   „indefinit“ in `pcg`, nie ausgelöst). Tschebyschow nach Saad Alg. 12.1 unverändert übernommen; Grad 2 spart
   genau 2 feine Produkte je Zyklus (aus dem Code gezählt: Grad − 1 mit Start null, Grad mit Start, dazu das Residuum).

## Nachweis schneller (Messung, 03.11.2026)

Punkt 4 der Liste. Auftrag: erst messen, dann entscheiden; Produktcode nur, wenn eine Maßnahme ergebnisgleich
ist und mindestens 3 % der Gesamtzeit bringt. Skript: `spikes/nachweis_zerlegung.py` (Modi `zerlege`,
`zusammenbau`, `loeser`; Interpreter `so_pardiso_venv`). Entwurf: Mehrgitter-Lauf 02.11. (`dichtefeld.npz`),
Produktweg wie `spikes/nachweis_streuung.py`, Zone 4 mm / R = 1 mm (Produktvorschrift). Ein Nachweis je
Prozess. Rohdaten im Scratchpad gehen verloren; die Zahlen stehen hier.

**Vorher festgelegte Kriterien (ergebnisgleich):** auf **demselben** Netz Nachgiebigkeit relativ ≤ 1e-9,
Auslastung relativ ≤ 1e-6, Verschiebung relativ (max |Δu| / max |u|) ≤ 1e-8, Ort des Maximums gleich.
Über neue Netze (fTetWild würfelt) nur als Band: Mittel ± Streuung gegen 0,0493 ± 0,6 % (n = 8, 2 mm).

**Wächter:** ein Hilfsprozess beendet den Spike bei mehr als 22 GB belegtem Systemspeicher. Er hat
**zweimal gegriffen** (2-mm-Zerlegung im alten Zustand: einmal im Zusammenbau, einmal mit schlankem
Zusammenbau in der Faktorisierung mit mtype 11; beide Male 22,2 GB belegt, davon etwa 8,5 GB durch andere
Programme). Eine Zerlegung des **alten** Nachweises bei 2 mm ließ sich deshalb heute nicht messen; die Zerlegung
unten ist am 3-mm-Netz (vollständig) und am 2-mm-Netz für fTetWild (gemessen, 115 und 123 s).

### Schritt 1: Zerlegung des alten Nachweises (3-mm-Netz, 87.534 Tetraeder, 423.762 Freiheitsgrade)

| Phase | Zeit s | Anteil | Kerne | Spitze Prozess GB |
|---|---:|---:|---:|---:|
| Vergröbern + Haut lesen | 1,9 | 0,8 % | 0,4 | 0,49 |
| fTetWild | 58,3 | 25,4 % | 1,8 | 0,43 |
| `baue_basis` | 1,9 | 0,8 % | 1,0 | 1,44 |
| Randbedingungen | 0,9 | 0,4 % | 1,0 | 1,53 |
| **Zusammenbau (scikit-fem)** | **144,8** | **63,1 %** | 1,0 | 6,53 |
| Schnitt auf freie Freiheitsgrade | 0,4 | 0,2 % | 1,0 | 3,95 |
| PARDISO Analyse / Faktorisierung / Lösen | 3,6 / 12,6 / 0,6 | 7,3 % | 4,7 / 6,0 / 5,7 | 8,98 |
| Spannungen, Auslastung, Glättung, Zone | 2,4 | 1,0 % | 1,0 | 3,92 |
| **Nachweis gesamt** | **229,4** | | | **8,98** |

Bei 2 mm (alt, vor dem Abbruch): fTetWild 115,5 s, `baue_basis` 4,2 s, Zusammenbau nach mehr als 5,5 min nicht
fertig; System beim Abbruch 22,2 GB belegt (Prozess geschätzt über 13 GB, nicht einzeln protokolliert). Hochgerechnet [A] (Zusammenbau linear in der Tetraederzahl, ×2,25): ~325 s
Zusammenbau, ~120 s fTetWild, ~90 s PARDISO; zusammen ~540 s, passend zu den gemessenen 539 bis 601 s.

**Amdahl-Schranke je Phase (vor den Experimenten, aus der 3-mm-Zerlegung):** Fällt eine Phase ganz weg, wird der
Nachweis höchstens 1/(1 − p) schneller: Zusammenbau 2,71×, fTetWild 1,34×, PARDISO 1,08×, Auswertung 1,010×,
Rest (Basis, Randbedingungen, Vergröbern, Schnitt) 1,02×. Folgerung: Zusammenbau zuerst; PARDISO nur, wenn es bei
2 mm größer wird oder Speicher spart; Auswertung (d) unter der 3-%-Schwelle, entfällt.

**Bitgleichheit ist schon heute nicht gegeben:** PARDISO (mtype 11, wie `pypardiso.spsolve`) gibt auf derselben
Matrix von Lauf zu Lauf verschiedene Bits (Verschiebung relativ 4e-13 bis 6e-13, gemessen zweimal); die Phasen
11/22/33 einzeln gegen den Produktaufruf (Phase 13): 5e-14 absolut, c relativ 1,6e-13. Deshalb gilt die Toleranz.

### Schritt 2: Maßnahmen

**Zusammenbau (3-mm-Netz, dasselbe Netz, je Variante Lösung und Auswertung):**

| Variante | Punkte/Tet | Zeit s | Kerne | Spitze GB | Matrix | c rel. | Auslastung rel. | Ort |
|---|---:|---:|---:|---:|---|---:|---:|---|
| Produkt (0 Fäden, Grad 4) | 11 | 145,3 | 1,0 | 6,45 | Bezug | | | |
| 6 Fäden, Grad 4 | 11 | 97,8 | 5,0 | 6,96 | **bitgleich** | 3,9e-14 | 2,8e-14 | gleich |
| 0 Fäden, Grad 2 (exakt) | 4 | 55,2 | 1,0 | 5,47 | 8,0e-16 | 7,8e-14 | 9,3e-14 | gleich |
| 6 Fäden, Grad 2 | 4 | 39,8 | 4,5 | 5,49 | 8,0e-16 | −4,7e-14 | −2,6e-14 | gleich |

- Der Integrand der Steifigkeit hat auf geraden P2-Tetraedern bei konstantem C Grad 2; scikit-fem nimmt
  standardmäßig Grad 4 (11 Punkte). Grad 2 (4 Punkte) integriert exakt; die Matrix weicht nur in der Rundung ab.
  Die Spannung (Mittel über die Punkte) bleibt der Schwerpunktwert (symmetrische Regeln): 1,7 → 0,8 s.
- Fäden: scikit-fem verteilt die 900 Paare (i, j) auf Python-Fäden; jeder Eintrag wird wie ohne Fäden berechnet.
  Mehr als 1,4 bis 1,5fach geht nicht (GIL zwischen vielen kleinen NumPy-Schritten).
- Teile bei Grad 2: Kern (Formauswertung) 51,4 s ohne / 34,4 s mit Fäden, Umwandlung COO → CSR 3,7 s. Der Kern ist
  also fast alles.

**PARDISO (3-mm-Matrix, 418.740 freie Freiheitsgrade, je zweimal):**

| Variante | Analyse s | Faktorisierung s | Lösen s | Faktor GB (iparm 17) | Nichtnullen L | Spitze GB | c rel. | Ort |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| mtype 11 (LU, wie `spsolve`) | 3,49 / 3,49 | 11,97 / 12,01 | 0,56 / 0,57 | 4,45 | 531,9 Mio. | 6,19 | −5,3e-13 / −3,7e-13 | gleich |
| mtype 2 (Cholesky, oberes Dreieck) | 2,02 / 2,08 | 6,20 / 6,26 | 0,49 / 0,53 | 2,33 | 277,5 Mio. | 3,68 | −1,0e-12 / −4,2e-13 | gleich |

- mtype 2 halbiert Faktor und Faktorisierungszeit; die Abweichung liegt in der Größe, in der mtype 11 selbst von
  Lauf zu Lauf streut. `pypardiso.spsolve` gibt zudem den Faktor nach dem Aufruf **nicht frei** (gemessen: 5,3 GB
  bleiben belegt, bis `free_memory` gerufen wird); das erklärt den „wachsenden Speicher über mehrere Netze im selben
  Prozess“ vom 02.11.2026.
- (c) Reihenfolge: PARDISO meldet mit iparm(1) = 0 schon iparm(2) = 3 (parallele verschachtelte Zerlegung); die
  Faktorisierung läuft auf 6,0 Kernen. Thread-Zahl über 6 (MKL_NUM_THREADS = 12) nicht gemessen; bei 6 echten Kernen
  ist dort wenig zu erwarten [A].

**Umgesetzt (ergebnisgleich, je ≥ 3 %):** Zusammenbau mit 6 Fäden (`tetraeder_fe.ZUSAMMENBAU_FAEDEN`, bitgleich),
exakte Punktregel im Nachweis (`exakter_quadraturgrad`, `baue_basis(..., quadraturgrad=...)`), PARDISO als
symmetrisch positiv definit mit Freigabe danach (`loese_tetraeder`). Am 3-mm-Netz: Zusammenbau 145 → 40 s
(−46 % des Nachweises), PARDISO 16,7 → 8,8 s (−3,4 %).

### Nachher: Produktweg bei 2 mm (3 Netze `zerlege` mit denselben Einstellungen + 1 Netz `nachweis_streuung`)

| Netz | Tetraeder | fTetWild s | Zusammenbau s | PARDISO s (davon Fakt.) | Auswertung s | gesamt s | Spitze GB | c | Auslastung |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| n2_1 | 208.982 | 121,4 | 92,3 | 49,2 (42,2) | 3,9 | 275,9 | 13,59 | 9,0283 | 0,04957 |
| n2_2 | 190.968 | 107,7 | 82,8 | 45,9 (39,7) | 3,5 | 248,3 | 12,70 | 9,0361 | 0,04922 |
| n2_3 | 197.198 | 117,9 | 85,6 | 46,2 (39,8) | 3,6 | 262,1 | 13,03 | 9,0319 | 0,04919 |
| Produkt `nachweis_am_netz` | 191.840 | 116,6 | | | | 258,1 | 10,99 | 9,0286 | 0,04966 |

- **Zeit 539 bis 601 s → 248 bis 276 s** (Faktor 2,1 bis 2,3), **Spitze 17,3 bis 19,3 GB → 11,0 bis 13,6 GB**.
  Die Spitze liegt jetzt in der Faktorisierung (Faktor 7,4 bis 7,9 GB) und im Zusammenbau (10,7 bis 11,6 GB).
- Auslastung der 4 Netze 0,04933 ± 0,43 % (n2) bzw. mit dem Produktnetz 0,04941 ± 0,47 % (n = 4), im Band der
  alten Werte 0,04927 ± 0,60 % (n = 8); c 9,0286 bis 9,0361 gegen 9,025 bis 9,045 vorher. Auf demselben Netz ist die
  Gleichheit oben gemessen (≤ 1e-12); über Netze gilt nur das Band.
- Neuer Anteil bei 2 mm: fTetWild 43 bis 45 %, Zusammenbau 33 %, PARDISO 18 %, Rest 5 %.

### (a) Nachweiskante 3 mm statt 2 mm (nur gemessen, nicht umgestellt)

| Kante | n | Auslastung (Werte) | Mittel ± Std | c Mittel ± Std | Zeit s | Spitze GB |
|---|---:|---|---|---|---|---|
| 2 mm (alt, Spike 03.11.) | 8 | | 0,04927 ± 0,60 % | 9,0330 ± 0,08 % | 539–601 | 17,3–19,3 |
| 2 mm (neu) | 3 | 0,04957 / 0,04922 / 0,04919 | 0,04933 ± 0,43 % | 9,0321 ± 0,04 % | 248–276 | 12,7–13,6 |
| 3 mm (neu; k3_1 mit altem Zusammenbau) | 3 | 0,04970 / 0,04895 / 0,04921 | 0,04929 ± 0,77 % | 9,0105 ± 0,09 % | 107–112 (k3_1: 229) | 5,1–5,2 |

- Auslastung 3 mm gegen 2 mm: Mittel +0,0 % (0,04929 gegen 0,04927 bzw. 0,04933), Bereiche überlappen voll; die
  Streuung ist bei 3 mm etwas größer (0,77 % gegen 0,43 bis 0,60 %, mit n = 3 nicht belegt).
- Nachgiebigkeit 3 mm **−0,24 bis −0,25 %** gegen 2 mm (9,0105 gegen 9,0321 neu bzw. 9,0330 alt), das gröbere Netz ist steifer; der Abstand ist
  größer als die Streuung (0,04 bis 0,09 %), also systematisch. Gegen die CalculiX-Referenz 9,0404 (1,25 mm, 02.11.):
  3 mm −0,33 %, 2 mm −0,09 %.
- Zeit 3 mm (neu) 107 bis 112 s gegen 248 bis 276 s bei 2 mm: **−58 %**; Speicher 5,1 statt 13 GB.
- **Vorschlag (nicht umgesetzt, Entscheidung des Nutzers):** Für dieses Bauteil wäre 3 mm in der Auslastung
  gleichwertig und in c 0,24 % weicher als die Referenz verfehlt. Gegen die Umstellung spricht die Begründung bei
  `NACHWEIS_MINDESTKANTE_MM`: ein Bauteil, dünnste Richtung 25 mm; ein zierlicheres Teil braucht das feinere Netz.
  Nach den Maßnahmen oben passt 2 mm wieder unter den Wächter; der Druck zur Umstellung ist kleiner geworden.

### Nicht umgesetzt, mit Zahl oder Grund

- **(b) Mehrere Lastfälle:** `nachweis_am_netz` ruft `loese_tetraeder` je Lastfall, und dieses baut die Matrix
  jedes Mal neu und faktorisiert neu. Das Beispiel hat einen Lastfall; gewinnen ließen sich je weiterem Lastfall
  Zusammenbau + Analyse + Faktorisierung (bei 2 mm etwa 85 + 5 + 40 s, Hochrechnung aus der Tabelle) [A]. Vorschlag:
  einmal bauen und faktorisieren, je Lastfall nur Phase 33 (0,5 bis 1,8 s). Nicht gemessen, kein Beispiel.
- **Eigener vektorisierter Zusammenbau** (B-Matrizen je Punkt, `einsum`): der Kern ist 34 s von 40 s (3 mm) bzw.
  ~85 s bei 2 mm. Schätzung, nicht gemessen: wenige Sekunden; Schranke: bis −30 % bei 2 mm. Nicht bitgleich zu
  scikit-fem, Rundung wie oben. Lohnt als eigener Schritt mit Gradienten-/Matrixtest.
- **(d) Auswertung** (Spannung, Glättung mit Python-Schleife über Tetraeder): 3,5 bis 3,9 s = 1,4 % bei 2 mm, unter
  3 %. Lohnt nicht.
- **(e) fTetWild:** läuft im Mittel auf 1,8 bis 2,0 Kernen (Prozessorzeit/Wandzeit), Speicher unter 0,5 GB. Ein
  Hebel im Programm fehlt: vor dem Netz gibt es nichts, womit es überlappen könnte, und `pytetwild` hat keine
  Fadenzahl in seiner Schnittstelle (nicht weiter untersucht). Es ist jetzt der größte Posten (43 bis 45 %).
- **P2 gegen P1** (nur als Frage): P1 bräuchte keinen Grad 2 und hätte ein Achtel der Freiheitsgrade, ist aber laut
  `docs/befunde.md` um 49 % zu steif. Bleibt P2.

### Durchsicht

1. **Analyse.**
   - *Gemessen:* Der alte Nachweis verbrachte 63 % im Zusammenbau von scikit-fem (einkernig, Grad 4) und hatte die
     Speicherspitze in der LU-Faktorisierung mit mtype 11. Nach den drei Maßnahmen: 2 mm in 248 bis 276 s statt 539
     bis 601 s, Spitze 11,0 bis 13,6 GB statt 17,3 bis 19,3 GB; auf demselben Netz Ergebnis relativ ≤ 1e-12 gleich,
     Ort des Maximums gleich.
   - *Gemessen:* PARDISO ist von Lauf zu Lauf nicht bitgleich (4e-13 bis 6e-13); „bitgleich“ war für den Nachweis
     nie erreichbar.
   - *[A]:* Die Zerlegung des **alten** 2-mm-Nachweises ist hochgerechnet (der Wächter brach ab); die alten
     Gesamtzeiten 539 bis 601 s sind gemessen (8 Netze, 03.11.).
   - *[A]:* Grad 2 ist exakt nur für **gerade** Tetraeder und konstantes C. fTetWild liefert gerade Tetraeder; ein
     künftiger Vernetzer mit gekrümmten Elementen bräuchte den Standardgrad. Steht im Docstring.
   - *[A]:* `ZUSAMMENBAU_FAEDEN = 6` ist für diesen 6-Kern-Rechner gemessen; auf anderen Rechnern ergebnisgleich,
     der Gewinn ungemessen.
   - *Gilt nicht mehr unbesehen:* „Programm-FE ist bei 0,9 Mio. Freiheitsgraden langsamer als ccx“ (CalculiX-Abschnitt,
     418 s gegen 194 s): das waren Zusammenbau Grad 4 und LU; neu bei 2 mm Zusammenbau + PARDISO ≈ 130 bis 140 s. Die
     Zeiten und Spitzen in „Streuung des Nachweises“ (570 bis 753 s, 16,3 bis 19,0 GB) und „Auslastung gegen
     Zonenweite“ (539 bis 601 s, 17,3 bis 19,3 GB) beschreiben den alten Stand. Die 17,6 GB „fTetWild“ im Skill
     `netzvergleich-spike` treffen nicht zu: fTetWild selbst blieb unter 0,5 GB, die Spitze lag im Zusammenbau
     und in der Faktorisierung.
2. **Aufräumen.** Kein toter Code entstanden; `pypardiso.spsolve` ist aus dem Produkt verschwunden. Der neue Spike
   ersetzt für Zeitfragen `spikes/nachweis_phasen.py` (26.10., SuperLU/Gmsh, bricht nicht ab, ist aber überholt) --
   Kandidat für die vorgemerkte Aufräumrunde, nicht jetzt gelöscht. Skill `netzvergleich-spike` nennt noch „fTetWild
   2 mm rund 17,6 GB“: Kandidat für dieselbe Runde.
3. **Optimierung.** Zusammenbau (3 mm, dasselbe Netz) 145,3 → 39,8 s; PARDISO-Faktorisierung 12,0 → 6,2 s, Faktor
   4,45 → 2,33 GB; Nachweis 2 mm 539–601 → 248–276 s, Spitze 17,3–19,3 → 11,0–13,6 GB.
4. **Richtigkeit.** Tests zuerst (in den drei Dateien 5 rot, 76 grün, 1 übersprungen; Faden-Bitgleichheit, exakter Grad,
   Quadraturgrad-Prüfung, Spannungsgleichheit, mtype 2 mit oberem Dreieck, Freigabe, Nachweis benutzt den exakten
   Grad), dann grün; der Vergleich echtes PARDISO gegen SuperLU läuft nur in `so_pardiso_venv` (dort 42 grün in
   `test_pardiso_nachweis.py` und `test_tetraeder_fe.py`), in `so` übersprungen. `python -m pytest` (so): **2570 grün, 1 übersprungen** (8 min 37 s). `ruff check` und
   `ruff format --check` sauber. Durchsicht gegen das Konzept: Ebene 3 verlangt den Nachweis am Tetraedernetz mit
   derselben Festigkeitsformel; Ansatzraum (P2), Werkstoff, Randbedingungen und Vorschrift unverändert, nur
   Quadratur (exakt) und Löserart (Cholesky statt LU derselben SPD-Matrix). Gegen die Primärquelle (oneMKL PARDISO):
   mtype 2 erwartet nur das obere Dreieck in CSR mit sortierten Spalten; `sp.triu(..., format="csr")` liefert das,
   `pypardiso` sortiert bei Bedarf nach. Keine Konzeptänderung.

## Voxel gegen echte Geometrie (Messung, 03.11.2026)

Punkt 5 der Merkliste. Spike: `spikes/voxel_gegen_netz.py` (Commit 779b5b8), unverändert gelaufen; kein
Produktcode geändert.

**Frage.** Das Voxelmodell rechnet c bei 1 mm rund 2,7 bis 3,3 % kleiner (steifer) als die konvergierte
Netzreferenz (c_Netz = 9,0404 N·mm, CalculiX auf fTetWild 1,25 mm; Abschnitt „CalculiX-Referenz für den Nachweis
am Netz“). Woher kommt der Rest: (1) Treppenstufen und Volumenabweichung, (2) Hexaeder-Schublocking, (3) Geometrie
(Entwurf gegen glatte STL), (4) Randbedingungen und Lasteinleitung? Und wie verhält sich die Auslastung bei
gleicher mm-Zone (4 mm) gegen die Netzreferenz 0,0493?

**Weg.** Die fertige Netzgeometrie des Laufs (`ergebnis.stl`, Druckkoordinaten, SHA-256
`2250cedc0446670b22a3c676b44de031ed5bf54b917dba4bc26013dcd67ca70d`, 82.956 Dreiecke, Volumen 140.133,3 mm³;
Lauf `lauf1mm` im Scratchpad) wird bei fünf Voxelkanten binär voxelisiert und mit dem Voxel-FE des Produkts
gerechnet (Gitter, Zonen, Lager, Kraft über `baue_aufgabe`; Löser „automatisch“; Auslastung Stufe „mittel“). Je h
ein eigener Prozess mit Speicherwache (Grenze 21 GB Systemlast; **nicht ausgelöst**, höchste Systemlast 14,3 GB).

```powershell
$py = "C:\Users\<user>\miniforge3\envs\so\python.exe"
$sp = "<Scratchpad>"
& $py -u spikes\voxel_gegen_netz.py --lauf "$sp\lauf1mm" --ausgabe "$sp\vgn_serie" --h 3 2 1.5 1.25 1.0 --teilvolumen --lagerzone --schlank
```

Ausgabe: `vgn_serie\voxel_gegen_netz.jsonl` (Scratchpad, geht verloren; die Zahlen stehen deshalb hier). Alle Zahlen
unten stammen aus dieser Datei; abgeleitete Spalten sind als „gerechnet“ gekennzeichnet.

### (a) c(h) binär gegen die Netzreferenz

c = F·u ohne 1/2, Druckkoordinaten, Last 100 N in −z, Material Bambu ABS. Abstand = (c − 9,0404) / 9,0404.

| h (mm) | Material-Elemente | Volumen Voxel (mm³) | Volumen gegen STL | c (N·mm) | Abstand zu c_Netz | Schritt c zum nächsten feineren h |
|---|---:|---:|---:|---:|---:|---:|
| 3 | 5.074 | 136.998 | −2,24 % | 8,4995 | −5,98 % | +0,2099 (+2,47 %) |
| 2 | 16.913 | 135.304 | −3,45 % | 8,7094 | −3,66 % | −0,3630 (−4,17 %) |
| 1,5 | 42.529 | 143.535 | +2,43 % | 8,3463 | −7,68 % | +0,3215 (+3,85 %) |
| 1,25 | 71.171 | 139.006 | −0,80 % | 8,6678 | −4,12 % | +0,0666 (+0,77 %) |
| 1 | 139.982 | 139.982 | −0,11 % | 8,7344 | −3,38 % | – |

Gerechnet, **[A]**: c · (1 + Volumenabweichung), also c für das volle STL-Volumen bei Steifigkeit ∝ Volumen
(fehlt Volumen, ist die Steifigkeit zu klein und c zu groß; Gegenstück bei Biegung: Faktor (1 + Abweichung)³):

| h (mm) | c auf STL-Volumen (∝ V) | Abstand zu c_Netz | c (∝ V³, Biegung) | Abstand zu c_Netz |
|---|---:|---:|---:|---:|
| 3 | 8,3093 | −8,09 % | 7,9417 | −12,15 % |
| 2 | 8,4092 | −6,98 % | 7,8396 | −13,28 % |
| 1,5 | 8,5490 | −5,44 % | 8,9691 | −0,79 % |
| 1,25 | 8,5981 | −4,89 % | 8,4603 | −6,42 % |
| 1 | 8,7250 | −3,49 % | 8,7061 | −3,70 % |

**Gemessen:**

- **c(h) ist nicht monoton** (+2,47 / −4,17 / +3,85 / +0,77 %). Das Volumen schwankt ebenso (−2,2 / −3,4 / +2,4 /
  −0,8 / −0,1 %), weil die Lage des Rasters zur Haut und die Randregel „mindestens halbes Volumen“ bei groben h
  um ±2 bis 3 % Volumen entscheiden. Die Richtung passt meist (2 → 1,5 mm: +5,9 Punkte Volumen, c −4,17 %), aber
  nicht immer (1,25 → 1 mm: +0,7 Punkte Volumen, c +0,77 %).
- **Das Voxelmodell rechnet trotz zu wenig Volumen steifer als das Netz.** Fehlendes Volumen macht das Voxelmodell
  weicher, c also größer; die Volumenabweichung wirkt damit der Lücke entgegen und kann sie nicht erklären. Mit
  auf das STL-Volumen skalierter Steifigkeit (**[A]**) wird die Lücke größer (1 mm: −3,49 statt −3,38 %), und die
  skalierte Folge steigt monoton (−8,09 / −6,98 / −5,44 / −4,89 / −3,49 %).
- Das Voxelmodell der STL (1 mm: 8,7344) liegt bei den früheren Werten: Entwurf mit CAD eingesetzt 8,74
  (+0,07 %), Dichtefeld 8,7961 (+0,71 %). Der Wechsel der Geometriequelle bei gleichem h ändert c um weniger als
  1 %.

**Richardson / Ordnung (nur [A]).** Mit den drei feinsten h (1,5 / 1,25 / 1) ergäbe die Anpassung
c = c∞ + a·h^p formal p = 9,0 und c∞ = 8,7447 (−3,27 %); mit (3 / 2 / 1) p = 5,5 und c∞ = 8,7350. Beide Ordnungen
sind unphysikalisch hoch und entstehen nur, weil c(h) nicht monoton ist: **Die Ordnung ist aus diesen Daten nicht
ableitbar, Richardson ist nicht belastbar.** Zur Spannweite des Möglichen (gerechnet aus den zwei feinsten Werten
mit **angenommener** Ordnung): p = 1 gäbe c∞ = 9,0008 (−0,44 %), p = 2 gäbe 8,8528 (−2,07 %). Ob die Lücke bei
h → 0 bleibt, entscheidet diese Reihe daher **nicht**; je nach angenommener Ordnung läge sie zwischen rund 0,4 und 3,4 %.

### (b) c mit Teilvolumen (Anhaltspunkt)

Elementsteifigkeit nach Volumenanteil im Voxel (4×4×4 Stützstellen), linear; obere Schranke der Steifigkeit, und
Elemente mit Anteil > 0 außerhalb der Binärmaske tragen mit (1.808 bis 11.423 Elemente). Kein reines Maß des
Treppenfehlers.

| h (mm) | teilweise gefüllte Elemente | davon außerhalb Binärmaske | Volumen gegen STL | c (N·mm) | Abstand zu c_Netz | gegen binär |
|---|---:|---:|---:|---:|---:|---:|
| 3 | 3.253 | 1.808 | −1,17 % | 8,1590 | −9,75 % | −4,01 % |
| 2 | 8.649 | 5.016 | +0,18 % | 8,0814 | −10,61 % | −7,21 % |
| 1,5 | 13.516 | 5.228 | +0,48 % | 8,3293 | −7,87 % | −0,20 % |
| 1,25 | 16.678 | 8.748 | +0,11 % | 8,5062 | −5,91 % | −1,86 % |
| 1 | 23.854 | 11.423 | −0,02 % | 8,6606 | −4,20 % | −0,84 % |

Gemessen: Die Teilvolumenzeile **vergrößert** den Abstand (bei 1 mm −4,20 statt −3,38 %), sie schließt ihn nicht: Die
Randelemente mit Anteil bringen bei gleichem Volumen (−0,02 %) zusätzliche Steifigkeit (Voigt-Schranke, auch
außerhalb der Binärmaske) und c sinkt weiter. Als Anhaltspunkt: Eine Glättung der Treppenfläche bringt c nicht
nach oben; die Treppe ist nicht die Ursache der zu hohen Voxelsteifigkeit.

### (c) Auslastung gegen 0,0493

Netzreferenz: Programm, fTetWild 2 mm, Zone 4 mm, R = 1 mm, Mittel aus 8 Netzen, Streuung 0,6 %.

| h (mm) | Produktvorschrift (Lagenzone, bis mm) | Abstand zu 0,0493 | Ort Maximum (Druckkoordinaten, mm) | mm-Zone 4 mm | Abstand zu 0,0493 | Ort Maximum, nächste Auswahl |
|---|---|---:|---|---:|---:|---|
| 3 | 0,0289 (12,1) | −41,3 % | (70,5 / 22,5 / 31,5), Lager 2, 60,2 mm | 0,0376 | −23,7 % | (16,5 / 7,5 / 64,5), Lager 1, 5,41 mm |
| 2 | 0,0340 (8,9) | −31,1 % | (21,0 / 11,0 / 63,0), Lager 1, 8,9 mm | 0,0440 | −10,7 % | (17,0 / 1,0 / 15,0), Lager 2, 4,50 mm |
| 1,5 | 0,0386 (6,7) | −21,8 % | (18,75 / 17,25 / 60,75), Lager 1, 6,3 mm | 0,0440 | −10,8 % | (17,25 / 20,25 / 60,75), Lager 1, 4,79 mm |
| 1,25 | 0,0447 (5,5) | −9,3 % | (16,875 / 4,375 / 13,125), Lager 2, 4,6 mm | 0,0456 | −7,5 % | (16,875 / 19,375 / 60,625), Lager 1, 4,40 mm |
| 1 | 0,0472 (4,5) | −4,2 % | (16,5 / 7,5 / 60,5), Lager 1, 4,02 mm | 0,0472 | −4,2 % | gleich |

Zusätzlich gemessen (nicht in der Tabelle): roh bewertbares Maximum 0,0487 / 0,0475 / 0,0457 / 0,0465 / 0,0480 bei
3 / 2 / 1,5 / 1,25 / 1 mm (Spalte `auslastung_roh_max_bewertbar`, ohne Glättung); Teilvolumenzeile bei Zone 4 mm
0,0373 / 0,0430 / 0,0437 / 0,0455 / 0,0473.

**Gemessen:**

- **Bei gleicher mm-Zone steigt die Voxel-Auslastung mit feinerem h stetig** (0,0376 → 0,0440 → 0,0440 → 0,0456 →
  0,0472) und liegt bei 1 mm 4,2 % unter dem Netz. Die Streuung der Netzreferenz (0,6 %) erklärt das nicht; der
  Abstand schrumpft von Schritt zu Schritt aber noch (1,25 → 1 mm: +3,5 %).
- Die früheren „−15 %“ (Voxel 0,047 gegen Netz 0,0554) verglichen **verschiedene Zonen**: Netz 0,0554 galt für
  R = 1 mm und Zone 3 mm, Voxel 0,047 war die Lagenzone bei 1 mm (4,5 mm). Bei gleicher Zone (4 mm) ist es −4,2 %.
  Die Zonenweite ändert die Netz-Auslastung selbst (0,0554 Zone 3 mm gegen 0,0493 Zone 4 mm).
- **Das Maximum sitzt bei 1 mm 4,02 mm von Lager 1 entfernt, also unmittelbar an der Zonengrenze von 4 mm.**
  Das gilt für 1,25 mm (4,40 mm) und 1,5 mm (4,79 mm) ähnlich: Das bewertete Maximum liegt am inneren Rand der
  erlaubten Zone und wandert mit ihr. Der Wert hängt damit stark von der Zone ab, nicht nur von der Diskretisierung.
  Bei 3 mm sitzt das Produktmaximum 60 mm vom Lager entfernt (Lagenzone 12,1 mm), also auf einem Ort ohne
  Lasteinleitung; dort ist die Vorschrift nicht mit dem Netz vergleichbar.
- Die Orte stimmen zwischen Voxel (16,5 / 7,5 / 60,5) und Netz (Ort des Maximums im Netznachweis) **nicht
  geprüft**; hier nicht verglichen, weil die Netzorte nicht in der JSONL stehen.

### (d) Lagerzone und Last: Voxelauswahl gegen STL-Facettenregel und Nennfläche

STL-Facettenregel (Mittelpunkt höchstens 0,5 mm von der Auswahl) auf die Dreiecke der STL angewandt: Lager 1 729
Facetten, 424 Eckpunkte, **350,0 mm²**; Lager 2 549 Facetten, 325 Eckpunkte, **274,1 mm²**; Kraft 3.005 Facetten,
1.588 Eckpunkte, **1.214,0 mm²**. Nennflächen (Zylinder): 392,7 / 392,7 / 1.178,1 mm². Die STL-Facettenregel
erfasst also **89,1 %** (Lager 1), **69,8 %** (Lager 2) und 103,0 % (Kraft) der Nennfläche; die Zahlen sind
unabhängig von h. Voxelfläche = freiliegende Elementflächen mit allen vier Knoten in der Auswahl. Spalte „Knoten“ =
alle Auswahlknoten / davon an der Oberfläche.

| h (mm) | Auswahl | Knoten alle / Oberfläche | Voxelfläche (mm²) | gegen STL-Facettenregel | gegen Nennfläche | größter Abstand eines Auswahlknotens zur Fläche (mm) |
|---|---|---|---:|---:|---:|---:|
| 3 | Lager 1 | 76 / 62 | 387,0 | +10,6 % | −1,5 % | 2,50 |
| 3 | Lager 2 | 71 / 64 | 423,0 | +54,4 % | +7,7 % | 2,50 |
| 3 | Kraft | 249 / 200 | 1.341,0 | +10,5 % | +13,8 % | 1,99 |
| 2 | Lager 1 | 226 / 147 | 484,0 | +38,3 % | +23,2 % | 1,97 |
| 2 | Lager 2 | 143 / 121 | 392,0 | +43,0 % | −0,2 % | 1,62 |
| 2 | Kraft | 567 / 454 | 1.560,0 | +28,5 % | +32,4 % | 1,93 |
| 1,5 | Lager 1 | 312 / 231 | 432,0 | +23,4 % | +10,0 % | 1,50 |
| 1,5 | Lager 2 | 259 / 182 | 346,5 | +26,4 % | −11,8 % | 1,41 |
| 1,5 | Kraft | 846 / 700 | 1.467,0 | +20,8 % | +24,5 % | 1,50 |
| 1,25 | Lager 1 | 387 / 303 | 403,1 | +15,2 % | +2,7 % | 1,25 |
| 1,25 | Lager 2 | 339 / 264 | 357,8 | +30,6 % | −8,9 % | 1,25 |
| 1,25 | Kraft | 1.041 / 1.009 | 1.487,5 | +22,5 % | +26,3 % | 1,25 |
| 1 | Lager 1 | 631 / 433 | 383,0 | +9,4 % | −2,5 % | 0,66 |
| 1 | Lager 2 | 517 / 373 | 329,0 | +20,1 % | −16,2 % | 0,66 |
| 1 | Kraft | 2.068 / 1.508 | 1.434,0 | +18,1 % | +21,7 % | 0,99 |

**Gemessen:**

- **Die Voxelfläche ist an jedem h und bei jeder Auswahl größer als die STL-Facettenregel** (+9 bis +54 %; bei 1 mm
  +9,4 % Lager 1, +20,1 % Lager 2, +18,1 % Kraft). Gegen die Nennfläche liegt sie bei den Lagern mal darüber, mal
  darunter (−16 bis +23 %), bei der Kraft stets darüber (+14 bis +32 %).
- Die Fläche ist wie c **nicht monoton in h** (Lager 1: 387 / 484 / 432 / 403 / 383 mm²), weil die Lage des Rasters
  zur Rundung entscheidet.
- Die Facettenregel erfasst bei Lager 2 nur 70 % der Nennfläche (274 von 393 mm²) und bei Lager 1 89 %: der
  Verdacht aus der Frage bestätigt sich **zahlenmäßig**; warum (Teilfläche der Bohrung von der Geometrie
  geschnitten, Auswahl der Facetten, Tessellierung) ist **nicht geprüft**.
- Die Voxelauswahl klemmt **auch Innenknoten**: bei 1 mm 631 − 433 = 198 Knoten (Lager 1) und 517 − 373 = 144
  (Lager 2), also 31 % bzw. 28 % der Auswahlknoten, bis zu 0,66 mm unter der Fläche. Die STL-Eckpunkte der
  Facettenregel sind 424 (Lager 1) und 325 (Lager 2) Knoten, die Voxel-Oberflächenknoten 433 und 373.

**Was daraus für die Steifigkeit der Lagerung folgt (Schluss aus früheren Messungen, nicht neu gemessen):** Im
Abschnitt „Lagerregel, eigenes Gitter-Netz und Verkaufsfrage“ (31.10.2026, `spikes/rand_regel_vergleich.py`) lag c
auf fTetWild 3 mm bei 8,460 (alle Knoten im Band 1 mm, also mit Innenknoten) gegen 8,974 (nur Randknoten, 1 mm),
9,076 (nur Randknoten, 0,3 mm) und 9,040 (Facettenregel 0,5 mm), also bis −6,4 % durch das Klemmen von Innenknoten
und −0,7 % durch ein breiteres Randband. Eine Lagerauswahl mit mehr geklemmten Knoten macht das Modell steifer;
das Vorzeichen stimmt mit der Lücke überein. Die Voxelauswahl klemmt weniger Innenknoten als die damalige
Programmregel (Tiefe 0,66 mm gegen 1 mm P2-Band), die Größenordnung des Effekts ist hier **nicht gemessen**.

### (e) Zeit und Speicher je h (Planung)

Spike mit `--schlank`; Zeiten des Kindprozesses je h (Binärzeile; die Zeilen Teilvolumen und Lagerzone laufen im
selben Prozess und sind in „Prozess“ enthalten).

| h (mm) | Freiheitsgrade | Aufbau mit Voxelisierung (s) | Operator (s) | Lösen (s) | Rechnung gesamt (s) | Prozess gesamt (s) | Spitze Arbeitssatz Kind (GB) | Systemlast max. (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 | 54.432 | 7,3 | 0,4 | 1,7 | 9,4 | 17,6 | 0,67 | 9,0 |
| 2 | 155.472 | 11,2 | 1,2 | 4,5 | 16,9 | 35,2 | 1,25 | 9,7 |
| 1,5 | 330.720 | 16,6 | 2,4 | 12,1 | 31,1 | 68,6 | 2,26 | 10,3 |
| 1,25 | 539.028 | 22,7 | 4,0 | 18,1 | 44,9 | 97,7 | 3,47 | 11,5 |
| 1 | 1.009.008 | 33,7 | 7,7 | 33,9 | 75,5 | 167,8 | 6,25 | 14,3 |

Die ganze Serie lief unter 7 Minuten (Summe der Prozesszeiten 387 s), Wächter nicht ausgelöst, Grundlast 8,2 bis
8,4 GB. Bei 1 mm bleibt die Systemlast mit 14,3 GB unter der Grenze 21 GB.

### (f) Trennung der Ursachen

Alle Rechnungen hier sind **[A]**-Rechnungen auf den gemessenen Zahlen.

1. **Volumen (Treppenstufen).** Fehlen dem Voxelmodell x % Volumen und ist die Steifigkeit ∝ Volumen, rechnet es
   rund x % zu weich (c zu groß). Das Voxelmodell rechnet aber **steifer** als das Netz; das fehlende Volumen
   (1 mm: 0,11 %) wirkt der Lücke also entgegen: skaliert auf das STL-Volumen wächst sie von −3,38 auf −3,49 %
   (bei Biegung, ∝ V³: −3,70 %). Die Treppenstufen erklären die Lücke bei 1 mm **nicht**, sie verdecken sie
   um 0,1 bis 0,3 Punkte. Bei 1,5 mm (+2,43 % Volumen) wirkt das Volumen in die andere Richtung (zu viel Material,
   zu steif): ein Teil der dortigen Lücke von −7,68 % (skaliert −5,44 %) ist Überschussvolumen.
2. **Geometriequelle.** CAD eingesetzt / STL-Voxel / Dichtefeld bei 1 mm: 8,74 / 8,7344 / 8,7961. Spanne unter
   1 %. Als Ursache der 3 % scheidet sie aus (soweit die Quellen das tragen: gleicher Entwurf, gleiche Rasterung).
3. **Lager und Last (4).** Mehr Auswahlfläche an Lager 1 und 2 (+9 / +20 % gegen STL) und 28 bis 31 % Innenknoten
   unter den geklemmten Knoten; aus der früheren Messung am Netz folgt, dass dieser Mechanismus c um mehrere
   Prozent drücken *kann* (bis −6,4 % bei Innenknoten im 1-mm-Band). Das Vorzeichen passt; die Größe für diese
   Voxelauswahl ist ungemessen.
4. **Schublocking (2).** Voll integrierte H8 überschätzen die Biegesteifigkeit (Kragbalken-Test in
   `docs/befunde.md`: −4,9 % bei 1.875 Freiheitsgraden gegen Timoshenko, −14 % bei 351). Das Vorzeichen passt zur
   Lücke. Wie viel Biegung in diesem Bauteil steckt und wie viele Elemente über die Dicke liegen, ist hier **nicht
   gemessen**.

**Was die Daten nicht trennen:** Locking (2) und Lager/Last (4) gegeneinander, und beide gegen eine verbleibende
Netzabhängigkeit der Referenz (c_Netz selbst hat +0,06 % Schritt zwischen den letzten beiden Netzen, ist aber ein
Vernetzer; siehe dort). Außerdem lässt die nicht monotone Reihe offen, ob c bei h → 0 noch steigt (Spanne
9,0008 bis 8,74 nach angenommener Ordnung 1 bis „keine“); die Reihe kann „Diskretisierung“ (Ordnung 1 mit
Treppen) nicht von „bleibende Lücke“ unterscheiden.

### Befund

**Gemessen:**

- Voxel-c (STL, binär, 1 mm) = 8,7344, −3,38 % gegen 9,0404; bei 1,25 mm −4,12 %. Volumen bei 1 mm −0,11 %
  (zu wenig, also weicher als es sein müsste).
- c(h) ist nicht monoton, Schwankungen bis 4 %; Richardson nicht belastbar.
- Geometriequelle (CAD, STL, Dichtefeld) ändert c bei 1 mm um unter 1 %.
- Teilvolumen schließt die Lücke nicht (−4,20 % bei 1 mm).
- Auslastung bei Zone 4 mm: 0,0472 gegen 0,0493 (−4,2 %) bei 1 mm, monoton steigend mit feinerem h; Maximum an der
  Zonengrenze (4,02 mm).
- Lager: Voxelfläche stets größer als die STL-Facettenregel (+9 bis +54 %); 28 bis 31 % der geklemmten Knoten bei
  1 mm sind Innenknoten; die Facettenregel erfasst bei Lager 2 nur 70 %, bei Lager 1 89 % der Nennfläche.

**Antwort auf die Frage (Gewissheit):**

- Die verbleibenden rund 3 % kommen bei 1 mm **nicht aus Volumen und Treppenstufen** (gemessen: 0,11 % *zu wenig*
  Volumen, das macht das Modell weicher und die Lücke um 0,1 bis 0,3 Punkte größer, [A]-Rechnung) und **nicht aus
  der Geometriequelle** (gemessen: unter 1 %).
- Übrig bleiben Schublocking und Lager/Last. Beide haben das passende Vorzeichen; **welcher Anteil von
  welchem stammt, ist nicht gemessen**. Der Lagerzonenbefund (Innenknoten, größere Fläche) und die Frühmessung am
  Netz (bis −6,4 % durch Innenknoten) machen Lager/Last zum **am wenigsten geprüften und am leichtesten prüfbaren**
  Kandidaten.
- Dass die Lücke bei h → 0 bleibt, ist **nicht gezeigt**: mit Ordnung 1 wäre sie fast weg (−0,44 %), mit Ordnung 2
  bleiben −2,1 %. Die Reihe entscheidet das nicht.

**Offen:** Wie die Auslastungs-Orte von Voxel und Netz zueinander liegen (Netzorte fehlen in der JSONL); ob die
Facettenregel bei Lager 2 die Nennfläche zu Recht nur zu 70 % erfasst oder die Bohrung dort geschnitten ist.

### Durchsicht

1. **Analyse.** *Gemessen:* alle Werte der Tabellen a bis e (JSONL des Laufs, Spike unverändert, STL-SHA-256 siehe
   oben). *[A], bleiben stehen:* Steifigkeit ∝ Volumen bzw. ∝ Dicke³ (Rechnung f); Teilvolumen-Zeile als Anhaltspunkt;
   Ordnung in der Richardson-Anpassung (nicht ableitbar); der Zusammenhang Lager-Innenknoten → c aus der
   Frühmessung am Netz, nicht an diesem Voxelmodell gemessen. *Gilt nicht mehr unbesehen:* (i) Die Zeile „Voxel,
   CAD eingesetzt: Auslastung 0,047, −15 %“ im Abschnitt „CalculiX-Referenz für den Nachweis am Netz“ verglich
   0,047 (Lagenzone 4,5 mm) mit 0,0554 (Zone 3 mm); bei gleicher mm-Zone (4 mm) sind es −4,2 % bei 1 mm. (ii) Die
   Deutung der c-Lücke als „Treppenfehler“ ist durch die Volumen- und Teilvolumenzeilen nicht gestützt; das
   fehlende Volumen wirkt in die Gegenrichtung. (iii)
   „Voxel-c 2,7 bis 3,3 % zu klein“: mit der STL als Quelle sind es −3,38 % bei 1 mm und −4,12 % bei 1,25 mm; c(h) ist
   nicht monoton, die Einzelzahl trägt keine Konvergenzaussage.
2. **Aufräumen.** Der Spike bleibt als Reproduktionsmessung (sein Befund wird hier zitiert). Es entstand kein
   toter Code. Keine zweite Herleitung. Scratchpad-Dateien (JSONL, Auswerteskripte) gehen verloren, die Zahlen
   stehen hier.
3. **Optimierung.** Keine (nichts geändert; die Laufzeiten stehen in e).
4. **Richtigkeit.** Spike lief unverändert, ein Lauf, keine Abbrüche, Systemlast unter der Grenze. Alle Zahlen aus
   der JSONL, abgeleitete Spalten gerechnet und gekennzeichnet. `ruff` und `pytest` nicht neu gelaufen, weil kein Code
   geändert wurde. Keine Konzeptänderung.

### Vorgemerkt (nächste Messschritte, nichts umgesetzt)

- (a) Voxel-c bei 1 mm mit Lager nur auf **Oberflächenknoten** (Innenknoten nicht klemmen) und mit Last/Lager
  fester Fläche: Δc misst den Lageranteil direkt (Spike-Schalter, kleiner Eingriff).
- (b) Dieselbe Reihe mit verschobenem Raster (Ursprung um h/2 oder h/3 versetzt) bei 1 und 1,25 mm: schätzt die
  Streuung durch die Rasterlage und zeigt, ob die Nichtmonotonie davon stammt.
- (c) Locking am Bauteil: Voxel gegen Hexaeder mit selektiv reduzierter Integration (Spike) oder das Tetraedernetz
  mit den Voxelknoten als Lager; nur wenn (a) die Lücke nicht schließt.
- (d) h = 0,8 mm (Rechnung allein, ohne Optimierung; die Spitze 9,7 GB bei schlankem Muster ist aus dem
  Abschnitt „Feinste Voxelgröße“ bekannt): zeigt, ob c noch steigt. Der Spike lehnt h unter 1 mm ab, bräuchte also
  eine Änderung.

## Mindestgröße: Abgleich von Variante B bei 1 mm (Messung, 03.11.2026)

Frage (Entscheidungen des Nutzers vom 03.11.2026, siehe „Mindestgröße: Vorschlag gegen graue Grate“): Wirkt die
reduzierte robuste Formulierung B bei 1 mm wie bei 2 mm, was kostet sie, genügt die billigere Näherung b1n (Volumen
der dilatierten Version ohne Überhangfilter), und was ändert die Festigkeitsbedingung am erodierten Entwurf?
Spike `spikes/mindestgroesse_abgleich.py` (Commit 27d9ff2), **unverändert**; Produktcode und Konzept unverändert.
Beispielbauteil `examples\.lauf_claude.yaml`, 1 mm, 270.525 aktive Elemente, Interpreter `so`. Rechenzeit insgesamt
rund 5,0 h (Summe der Wandzeiten), als Hintergrundjobs nacheinander, nichts Schweres parallel; die Speicherwache
(21 GB System) hat nie ausgelöst.

### Aufruf

Vorlauf: v0 von der Grundverteilung bis Iteration 50 (danach p = 3, β = 4). Von diesem Checkpoint setzen alle drei
Varianten fort, je 100 Iterationen bis Iteration 150 (β = 16 ab Iteration 100):

```powershell
$py = "C:\Users\<user>\miniforge3\envs\so\python.exe"
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante v0 --start grund --iterationen 50 --beta-ende 16 --festigkeit mittel --zwischen 0 --ohne-netz --schlank --gc --ausgabe "$o\vorlauf"
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante v0  --start "$o\vorlauf\checkpoint.npz" --iterationen 100 --beta-ende 16 --festigkeit mittel --zwischen 25 --schlank --gc --ausgabe "$o\v0"
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1  --start "$o\vorlauf\checkpoint.npz" --iterationen 100 --beta-ende 16 --festigkeit ero    --zwischen 25 --schlank --gc --ausgabe "$o\b1"
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1n --start "$o\vorlauf\checkpoint.npz" --iterationen 100 --beta-ende 16 --festigkeit ero    --zwischen 25 --schlank --gc --ausgabe "$o\b1n"
```

R_xy = 5,1213 mm (Produkt), Schwellen 0,75 / 0,5 / 0,25, beta-Ende 16 in allen Läufen. Nachbewertung der drei
Endentwürfe (`x_ende.npy`) mit `schleifenauslastung` und `pruefe_festigkeit` des Produkts sowie dem Voxelvergleich
der Endentwürfe in einem Scratchpad-Skript (kein Spike, kein Produktcode). Alle Zahlen unten stammen aus
`abgleich.jsonl` je Lauf bzw. aus dieser Nachbewertung.

**Vergleichbarkeit.** Alle drei Läufe setzen denselben Vorlauf-Checkpoint (Iteration 50, p = 3, β = 4; Zustand dort
nach v0: c = 11,20, Grauanteil ρ 19,3 %) fort. Es ist also **keine** vollständige B-Optimierung von Iteration 0 an;
die 2-mm-Messung war es. Zwischenstände bei Iteration 74, 99, 124 sind mit der festen Schwelle 0,5 bewertet, das
Ende mit der Schwelle aus `fertiges_netz` (Bisektion, 0,4718 bis 0,4776); Zwischenstände und Ende sind deshalb nicht
Zahl für Zahl vergleichbar. Die Grundlast des Rechners war bei Vorlauf und v0 höher (vor dem Start 13,9 bzw. 12,9 GB
belegt) als bei b1 und b1n (8,1 und 8,3 GB); der Einfluss auf die Zeiten ist nicht gemessen.

### a) Endwerte, Iteration 150, mittlerer Entwurf (η = 0,5), β = 16

| Var. | Festigkeit | c Kette | c binär | V ξ | Grau ξ | Voxel ξ < 3 mm | Voxel ξ < 2,5 mm | Netz < 3 mm / Stellen | Brücken | Schwelle |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v0 | mittel | 8,7931 | 8,7384 | 0,49995 | 3,65 % | 0,778 % | 0,719 % | 0,717 % / 365 | 1 | 0,4776 |
| **b1** | ero | 9,2899 | 9,3128 (+6,57 %) | 0,50016 | 2,04 % | 0,104 % | 0,083 % | **0,1025 % / 59** | **0** | 0,4718 |
| **b1n** | ero | 9,2688 | 9,2670 (+6,05 %) | 0,50010 | 1,93 % | 0,102 % | 0,084 % | **0,0605 % / 43** | **0** | 0,4771 |

Grauanteil ρ des mittleren Entwurfs: v0 4,75 %, b1 2,92 %, b1n 2,86 %. c Kette = scharfe Lösung am Dichtefeld der
Kette, c binär = scharfe Lösung am bei der Schwelle binarisierten Feld (Spike-Messung `bewerte`). Die Beanstandung
des Beispielbauteils im Produktlauf (0,71 % / 371 Stellen / 1 Brücke) ist mit v0 hier (0,717 % / 365 / 1)
reproduziert. Relativ zu v0: Netzanteil b1 −85,7 %, b1n −91,6 %; Stellen −83,8 % bzw. −88,2 %; Voxelanteil ξ < 3 mm
−86,7 % bzw. −86,9 %.

**Verlauf (Zwischenstände, Schwelle 0,5; Ende mit Bisektionsschwelle):**

| It. | v0 c binär | v0 Voxel ξ<3 | b1 c binär | b1 Voxel ξ<3 | b1n c binär | b1n Voxel ξ<3 |
|---:|---:|---:|---:|---:|---:|---:|
| 74 | 8,8352 | 0,631 % | 9,3370 | 0,077 % | 9,1631 | 0,088 % |
| 99 | 8,7821 | 0,707 % | 9,3560 | 0,114 % | 9,2694 | 0,122 % |
| 124 | 8,7583 | 0,784 % | 9,3233 | 0,097 % | 9,2686 | 0,119 % |
| 150 (Ende) | 8,7384 | 0,778 % | 9,3128 | 0,104 % | 9,2670 | 0,102 % |

Dünne Voxel (Öffnung 3 mm, ξ ≥ Schwelle): v0 1.012 → 1.109 → 1.265 → 1.251; b1 148 → 218 → 167 → 181; b1n 175 →
239 → 235 → 202. Bei v0 wächst der dünne Anteil mit der Binarisierung, bei b1 und b1n bleibt er von Beginn an klein.
Das c der Schleife (v0: Kette, b1/b1n: erodierter Entwurf) wandert in den Iterationen 130 bis 149 nur noch wenig
(v0 8,7928 bis 8,8025, b1 10,8855 bis 10,9048, b1n 10,9380 bis 10,9488): die Läufe sind eingeschwungen.

**Rechenaufwand (je Variante 100 Iterationen):**

| Var. | s/It Median (It. 50–149) | It. 50–74 | It. 140–149 | CG Zustand / adj. (Median, max je It.) | Rückfälle | Spitze Kind | System max | `lauf_s` / Wand |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| v0 | 34,0 | 34,0 | 27,0 | 19 / 7 (max 27 / 22) | 0 | 6,36 GB | 19,50 GB | 3.922 s / 4.140 s |
| b1 | 78,2 | 95,2 | 36,8 | 24 / 62 (max 73 / 83) | 0 | 7,50 GB | 15,38 GB | 7.860 s / 8.048 s |
| b1n | 32,3 | 49,5 | 24,1 | 19,5 / 8 (max 53 / 42) | 0 | 6,40 GB | 15,35 GB | 3.861 s / 4.015 s |

Vorlauf: 1.886 s, Spitze 6,18 GB, System max 18,87 GB. `lauf_s` ist die Schleife; die Wand-Zeit enthält zusätzlich
drei Zwischenbewertungen (86 bis 124 s je Stück), die Endbewertung mit Netz (139 bis 195 s) und den Aufbau.
CG-Schritte: je Iteration der größere Wert der Lösungen, Median bzw. Maximum über die 100 Iterationen.

### b) Wirkt B bei 1 mm wie bei 2 mm?

| | v0 2 mm | b1 2 mm | v0 1 mm | b1 1 mm | b1n 1 mm |
|---|---:|---:|---:|---:|---:|
| Netz < 3 mm / Stellen | 1,020 % / 293 | 0,088 % / 51 | 0,717 % / 365 | 0,1025 % / 59 | 0,0605 % / 43 |
| Brücken | 2 | 0 | 1 | 0 | 0 |
| c binär gegen v0 | | +1,4 % | | **+6,57 %** | +6,05 % |
| Grauanteil ρ | 2,4 % | 5,1 % | 4,75 % | 2,92 % | 2,86 % |
| Zeit je It., Kosten gegen v0 | | +34 % | | +36 % (It. 140–149); +130 % (Median It. 50–149) | −11 % (It. 140–149); −5 % (Median) |

(2-mm-Werte aus „Mindestgröße: Vorschlag gegen graue Grate“, 150 Iterationen von Iteration 0, ohne
Festigkeitsbedingung; 1 mm: Fortsetzung ab Iteration 50 mit Festigkeitsbedingung. **Nicht gleich angelegt.**)

### c) b1n gegen b1

| | b1 | b1n |
|---|---:|---:|
| Volumen ohne Filter / mit Filter, am eigenen Entwurf | +4,65 % (It. 50), +8,61 % (70), +6,73 % (100), +5,04 % (140), +4,77 % (Ende) | +0,243 % (74), +0,079 % (99), −0,040 % (124), −0,029 % (Ende) |
| V*_dil am Ende | 0,56610 | 0,56774 (+0,29 %) |
| V_dil exakt (mit Filter) am Ende | 0,56609 | 0,56790 (+0,32 % gegen b1) |
| c binär | 9,3128 | 9,2670 (−0,49 %) |
| Netz < 3 mm / Stellen | 0,1025 % / 59 | 0,0605 % / 43 |
| Voxel ξ < 3 mm | 0,104 % | 0,102 % |
| Brücken | 0 | 0 |
| s/It It. 140–149; Median 50–149 | 36,8; 78,2 | 24,1; 32,3 |

Das Volumen der Näherung weicht **am Entwurf von b1** um 4,7 bis 8,6 % vom genauen ab, am Entwurf von b1n um unter
0,25 % (gemessen). Wer die Näherung optimiert, bekommt also einen Entwurf, in dem der Überhangfilter das dilatierte
Volumen kaum noch ändert; ob b1 dilatiertes Material hält, das der Überhangfilter wegnimmt, ist die naheliegende
Deutung [A], nicht geprüft. Die Schranke V*_dil wird im Lauf alle 10 Iterationen nachgeführt (Gl. 13), in b1n mit
dem Volumen der Näherung. Gegen b1 sind 2,6 % der aktiven Voxel (7.045) verschieden, IoU 0,949.

### d) Festigkeit am erodierten Entwurf

| Var. | G am Ende (Schleife) | Auslastung mittel, binär (`pruefe_festigkeit`) | niedrig | Ort mittel (mm) | `schleifenauslastung` grau / binär |
|---|---:|---:|---:|---|---|
| v0 (mittlerer Entwurf) | 0,0474 | 0,0471 | 0,0540 | (16,5; 7,5; 60,5) | 0,0474 / 0,0480 |
| b1 (erodiert) | 0,0644 | 0,0525 (+11,5 %) | 0,0596 | (16,5; 11,5; 60,5) | 0,2796 / 0,0535 |
| b1n (erodiert) | 0,0668 | 0,0526 (+11,7 %) | 0,0586 | (16,5; 7,5; 60,5) | 0,0896 / 0,0718 |

- G ist in allen Läufen **weit unter der Grenze 1** (0,047 bis 0,067): Die Festigkeitsbedingung hat an diesem
  Bauteil im Endzustand in keiner Variante gewirkt (b1n überschritt 1 kurz beim Ausschlag nach It. 60: G 5,26 bei
  It. 63). Das Maximum der Auslastung (mittel) liegt bei v0 und b1n im selben Element (253233), bei b1 in 253845
  (Abstand 4 mm in y). G aus verschiedenen Läufen ist wegen der adaptiven Normierung c_k nicht vergleichbar
  (Hinweis in `strength/pruefung.py`); gerechnet wurde deshalb die harte Auslastung am binarisierten Endentwurf
  (`pruefe_festigkeit`), unabhängig von c_k.
- Nachgiebigkeit gegen v0 (c binär): b1 +6,57 %, b1n +6,05 %.
- Struktur gegen v0 (Voxel ξ ≥ Schwelle der jeweiligen Variante): b1 9,72 % der aktiven Voxel verschieden (26.300;
  13.164 nur in v0, 13.136 nur in b1), IoU 0,822; b1n 9,29 % (25.119), IoU 0,829. Das ist eine deutliche
  Umverteilung, ohne dass sich das Volumen ändert (V ξ 0,49995 / 0,50016 / 0,50010).
- Laufzeit: `ero` braucht keine zweite FE-Lösung und keine zweite Kette für die Festigkeit. b1n (ero) liegt im Median
  bei 32,3 s gegen 34,0 s (v0, mittel); der Unterschied mischt Variante und Festigkeitsort, ein b1n-Lauf mit
  `mittel` fehlt.

### e) Meldet B noch eine Brücke?

**Nein:** b1 0 Brücken, b1n 0 Brücken (Netzprüfung `pruefe_bruecken` am fertigen Netz). Nur v0 meldet eine
(wie im Produktlauf). Ein erodierter Brückenanker ist nach der Entscheidung des Nutzers daher nicht nötig; Ort und
Spanne entfallen.

### Befund

**Gemessen** (je Variante ein Lauf, deterministisch):

- B wirkt bei 1 mm wie bei 2 mm: Netzanteil unter 3 mm −86 % (b1) bzw. −92 % (b1n), Stellen 365 → 59 bzw. 43,
  Voxelanteil −87 %, Brücken 1 → 0. 2 mm: −91 %, 293 → 51, 2 → 0.
- Der Preis ist bei 1 mm höher als bei 2 mm: c binär +6,57 % (b1), +6,05 % (b1n) gegen +1,4 % bei 2 mm.
- Die Näherung b1n ist in keiner gemessenen Größe schlechter als b1 (c binär −0,49 %, Netzanteil 0,0605 gegen
  0,1025 %, Stellen 43 gegen 59, Brücken gleich) und im eingeschwungenen Zustand 24,1 gegen 36,8 s je Iteration.
- Im eingeschwungenen Zustand (It. 140–149) kostet b1 +36 % je Iteration gegen v0, b1n −11 % (mit anderer
  Festigkeitsrechnung, siehe d).
- Über die gesamten 100 Iterationen kostet b1 im Median +130 % (78,2 gegen 34,0 s) und 3.938 s mehr `lauf_s` als v0
  (+66 min); b1n liegt bei v0 (−5 % im Median). Der größte Teil des b1-Mehraufwands in It. 75–125 liegt in den
  CG-Schritten der Adjungierten (Median 62 gegen 8 bei b1n; gemessen), nicht in der zusätzlichen Überhangkette
  (8,1 s je Iteration, Abschnitt „Vorschlag gegen graue Grate“).
- Beide robusten Läufe zeigen nach der ersten Nachführung von V*_dil (It. 60) einen Ausschlag der Nachgiebigkeit:
  b1 (V* 0,6271 → 0,5576) c_ero 10,15 (It. 60) → 12,63 → 20,86 (It. 62), G 0,45; b1n (V* 0,6562 → 0,5557) 9,52 → 11,77
  → 18,69 → 183,86 (It. 63), G 5,26. Bei b1 liegt c in It. 70 bei 12,11, bei b1n bei 12,49; danach folgt der
  gewohnte Abstieg. Die Ursache ist wahrscheinlich die Fortsetzung eines Zustands mit 19 % Grauanteil und β = 4, in
  dem V_dil/V_int weit vom Endwert liegt [A, nicht geprüft]; ein Vollauf von Iteration 0 zeigt den Ausschlag
  womöglich nicht.
- Festigkeitsbedingung: nirgends aktiv (G ≤ 0,067).

**[A], bleiben stehen:**

- Ob eine vollständige B-Optimierung von Iteration 0 an (ohne den Ausschlag nach der Nachführung) dieselben Zahlen
  liefert, ist **nicht gemessen**. Ebenso die Übertragbarkeit der +6 % c auf andere Bauteile.
- Warum b1 in der Mitte des Laufs 62 CG-Schritte je Adjungierte braucht und b1n 8: nicht untersucht. Die Vermutung,
  der Entwurf mit genauem Überhang-Volumen sei schlechter konditioniert, ist ungeprüft.
- Das Maximum der `schleifenauslastung` am grauen mittleren Entwurf von b1 (0,2796 gegen 0,0535 binär) ist nicht
  lokalisiert; am gedruckten (binären) Entwurf ist die Auslastung 0,0535.
- Ob die verbleibenden 59 bzw. 43 Stellen (0,10 bzw. 0,06 %) an Zonengrenzen, an der Binarisierungsschwelle oder an
  echten Graten liegen, ist nicht untersucht (Lage nicht ausgewertet).
- Der Unterschied b1 / b1n in c binär (−0,49 %) und in der Stellenzahl (59 gegen 43) ist mit einem Lauf je Variante
  **nicht auf Signifikanz geprüft**; belastbar ist nur, dass b1n nicht schlechter ist.
- Zeiten von Vorlauf und v0 bei höherer Grundlast gemessen (12,9 bis 13,9 GB belegt gegen 8,1 bis 8,3 GB).

### f) Offene Punkte (die Daten entscheiden sie nicht)

- **R_xy:** nicht variiert (5,12 mm = 5,1 Voxel). Ob R_xy = d_min (3 mm = 3 Voxel bei 1 mm; bei 2 mm wirkungslos, b2)
  genügt und billiger ist, ist bei 1 mm ungemessen. Die Konzeptformel R_xy = d_min/0,59 wird nach Entscheidung des
  Nutzers erst jetzt berichtigt, **mit der Zahl dieser Messung** (B bei R = 5,12 mm: Stellen −84 bis −88 %).
- **Schwellen 0,75 / 0,25:** nicht variiert.
- **β-Ende 16:** der Grauanteil ξ ist mit 2,0 bzw. 1,9 % kleiner als bei v0 (3,65 %); der Lauf mit β-Ende 32 entfiel.
- **Festigkeit ero / mittel:** nicht entschieden, weil die Bedingung nirgends bindet. Ein Lastfall mit aktiver
  Festigkeit bräuchte einen eigenen Lauf. Gemessen: G am erodierten Entwurf (0,064 bis 0,067) liegt über der harten
  Auslastung am gedruckten (0,0525); da c_k G dem Maximum angleicht, ist `ero` die vorsichtigere Wahl [A].
- **Wahl b1 oder b1n:** Die Daten sprechen für b1n (gleiche Wirkung, keine zweite Überhangkette); offen bleibt,
  ob die Näherung bei Bauteilen mit viel Überhang im dilatierten Entwurf dieselbe Güte hat (ein Bauteil gemessen).

### Durchsicht

1. **Analyse.** *Gemessen:* alle Zahlen oben (abgleich.jsonl je Lauf, Nachbewertung). *[A], bleiben stehen:* die
   Übertragung auf Vollläufe von Iteration 0, die Ursache der hohen CG-Zahlen bei b1, die Ursache der übrigen 43 bis
   59 Stellen, die Wirkung kleinerer R_xy oder anderer Schwellen. *Gilt nicht mehr unbesehen:* (i) „c binär +1,4 %“
   (Abschnitt „Vorschlag gegen graue Grate“, 2 mm) nicht auf 1 mm übertragbar: +6,6 % / +6,1 % in dieser
   Fortsetzung. (ii) „Laufzeit +34 bis +38 % (+21 min je 150 It.)“ gilt nur im eingeschwungenen Zustand für b1
   (+36 % in It. 140–149); über die 100 Iterationen waren es +66 min gegen v0 in b1 wegen der CG-Schritte. (iii) Die
   Näherung ohne Überhangfilter „weicht um x % ab“ hängt vom Entwurf ab: 4,7 bis 8,6 % am Entwurf von b1, unter 0,25 %
   am Entwurf von b1n. (iv) Die Kostenzeile „B reduziert robust +8,3 s je It.“ gilt für die Ketten; der Mehraufwand
   in der Mitte des Laufs ist größer und von den CG-Schritten bestimmt.
2. **Aufräumen.** Spike unverändert, bleibt als Reproduktionsmessung. Scratchpad-Skripte (`auswerten_abgleich.py`,
   `tabellen_abgleich.py`, `nachauswertung_abgleich.py`, `abgleich_rest.ps1`) und die Rohdaten unter
   `scratchpad\abgleich_1mm` (JSONL, Checkpoints, `x_ende.npy`, Logs) gehen verloren, die Zahlen stehen hier. Wird B
   eingebaut, braucht der Abgleich im Test die Zahlen dieser Messung als Referenz (Vorlauf-Checkpoint neu erzeugen).
3. **Optimierung.** Keine (nichts geändert; Laufzeiten stehen oben).
4. **Richtigkeit.** Spike unverändert, alle Läufe mit Rückgabewert 0 und ohne Wache-Abbruch (System max 19,50 GB bei
   Grenze 21 GB), Rückfälle 0. Alle Zahlen aus den JSONL-Dateien bzw. aus `nachauswertung.log`; abgeleitete Prozentwerte
   gerechnet. Gegenprobe: `pruefe_festigkeit` liefert die Nachgiebigkeit der Stufe „mittel“ gleich dem `c_binaer` der
   JSONL (8,7384 / 9,3128 / 9,2670). `pytest`, `ruff` nicht gelaufen, weil kein Code geändert wurde. Gradiententests
   des Spikes nicht erneut gelaufen. Keine Konzeptänderung; die Berichtigung von R_xy = d_min/0,59 steht aus.

## Mindestgröße: Vollauf b1n und R_xy = 3 mm bei 1 mm (Messung, 04.11.2026)

Anlass: Der Nutzer hat nach „Mindestgröße: Abgleich von Variante B bei 1 mm“ (03.11.2026) entschieden, b1n einzubauen,
und vorher zwei Prüfungen verlangt: (1) b1n als **Vollauf von Iteration 0** (der Abgleich war eine Fortsetzung ab
Iteration 50; der Ausschlag nach der ersten Nachführung von V*_dil bei Iteration 60 war offen), (2) einen Lauf mit
R_xy = 3 mm statt 5,12 mm (die Konzeptformel R_xy = d_min/0,59 soll danach mit Zahlen berichtigt werden). Spike
`spikes/mindestgroesse_abgleich.py` (Commit 27d9ff2), **unverändert**; Produktcode und Konzept unverändert.
Beispielbauteil `examples\.lauf_claude.yaml`, 1 mm, 270.525 aktive Elemente, Interpreter `so`. Die beiden Läufe liefen
nacheinander als Hintergrundjob, nichts Schweres parallel. Die Speicherwache (21 GB System) hat nie ausgelöst, Rückfälle
in beiden Läufen 0. Alle Zahlen stammen aus `abgleich.jsonl` je Lauf bzw. aus der Nachauswertung (`pruefe_festigkeit`,
`schleifenauslastung`, Voxelvergleich) in Scratchpad-Skripten, nichts geschätzt.

### Aufruf

`--start grund` ist mit b1n und `--festigkeit ero` zulässig (abgelehnt wird nur v0 mit `ero`); ein v0-Vorlauf war nicht
nötig.

```powershell
$py = "C:\Users\<user>\miniforge3\envs\so\python.exe"
# (1) Vollauf b1n von Iteration 0, R_xy = 5,1213 mm (Produkt)
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1n --start grund --iterationen 150 --beta-ende 16 --festigkeit ero --zwischen 25 --schlank --gc --ausgabe "$sp\abgleich_voll"
# (2) R_xy = 3 mm, Fortsetzung ab dem v0-Vorlauf (Iteration 50) wie im Abgleich
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1n --r-xy 3.0 --start "$sp\abgleich_1mm\vorlauf\checkpoint.npz" --iterationen 100 --beta-ende 16 --festigkeit ero --zwischen 25 --schlank --gc --ausgabe "$sp\abgleich_r3"
```

Schwellen 0,75 / 0,5 / 0,25, β-Ende 16 wie im Abgleich. Wandzeit: Vollauf 5.173 s (Schleife 4.987 s), R3 3.647 s
(Schleife 3.478 s). Spitze Kind 6,93 GB bzw. 6,45 GB, System max 15,24 GB bzw. 15,29 GB, Grundlast vor dem Start 8,96 bzw.
8,57 GB (Abgleich v0: 12,9 GB; die Zeiten von v0 sind darum nur eingeschränkt vergleichbar).

### a) Vollauf b1n von Iteration 0 (R_xy = 5,12 mm)

**Ausschläge.** Die Schleife hat p und β gestuft (β = 1, 2 ab It. 25, 4 ab It. 50, 8 ab It. 75, 16 ab It. 100). V*_dil
wird alle 10 Iterationen nachgeführt. Die größten Ausschläge liegen bei den **β-Wechseln**, nicht bei den Nachführungen:

| Iteration | Anlass | c vorher | c am Ausschlag | G | Abklingen |
|---:|---|---:|---:|---:|---|
| 25 | β 1 → 2 | 11,43 | 18,69 (It. 25), 25,80 (It. 26) | 0,19 | It. 29: 13,31; It. 30: 13,72; It. 35: 11,14 |
| 50 | β 2 → 4, zugleich Nachführung (V*_dil 0,5403 → 0,5705) | 11,30 | **675,1** | **26,32** | It. 51: 21,4; It. 52: 13,6; It. 53: 12,4; rund 3 Iterationen |
| 75 | β 4 → 8 | 11,60 | **272,3** | **14,94** | It. 76: 13,2 (G 0,11); It. 77: 12,05; rund 7 Iterationen |
| 100 | β 8 → 16 | 11,36 | kein Ausschlag (11,19) | 0,07 | – |

- G liegt nur in den Iterationen 50 und 75 über 1 (sonst höchstens 0,19).
- Die Nachführungen bei It. 60, 70, 80, 90 usw. erzeugen **keinen** Ausschlag (c bei It. 60: 11,7; V*_dil 0,5705 →
  0,5662). Der Ausschlag nach It. 60 im Abgleich entstand also nicht „bei jeder Nachführung“.
- Dass der β-Wechsel die Ursache ist, folgt hier aus dem zeitlichen Zusammenfallen (drei von vier Wechseln, kein
  Ausschlag bei It. 100). Ein Gegenversuch (β-Wechsel ohne Nachführung, kleinere Schritte) wurde nicht gemacht [A].
- Im **Abgleichlauf** b1n (Fortsetzung ab Iteration 50, β = 4 vom ersten Schritt an) liegt schon die **erste
  Iteration (It. 50) bei c = 1954,5 und G = 65,9**, It. 51: c = 101,4, G = 5,66. Das fehlt im alten Abschnitt (dort steht
  nur der Ausschlag 183,86 bei It. 63 nach der Nachführung bei It. 60, G 5,26). Der Abgleichlauf R = 5,12 mm hat damit
  G > 1 in den Iterationen 50, 51 und 63, c > 20 in 50, 51, 63, 64.

**Verlauf Zwischenstände und Ende** (Schwelle 0,5; Ende mit Bisektionsschwelle 0,4831):

| It. | c binär | Voxel ξ < 3 mm | dünne Voxel | Grau ξ |
|---:|---:|---:|---:|---:|
| 24 | 10,0642 | 2,077 % | 3.164 | 0,446 |
| 49 | 8,9921 | 0,950 % | 1.507 | 0,209 |
| 74 | 9,1168 | 0,930 % | 1.452 | 0,129 |
| 99 | 9,1815 | 0,796 % | 1.232 | 0,059 |
| 124 | 9,1692 | 0,744 % | 1.165 | 0,023 |
| 150 (Ende) | 9,1502 | 0,712 % | 1.133 | 0,022 |

Ende, Iteration 150: c Kette 9,1628, c binär 9,1502, V ξ 0,50040, Grau ξ 2,19 %, Grau ρ 3,05 %, Voxel ξ < 2,5 mm
0,547 %, V_dil exakt 0,56968, V_dil ohne Überhangfilter 0,56798 (Abweichung −0,30 %), G 0,0746.
**Netz unter 3 mm: 1,143 % der Fläche, 479 Stellen, Brücken 0.**

**Vergleich** (Endwerte, 1 mm):

| | v0 (Abgleich) | v0 (Produktlauf) | b1n Abgleich (ab It. 50) | **b1n Vollauf** |
|---|---:|---:|---:|---:|
| Netz < 3 mm | 0,717 % | 0,71 % | 0,0605 % | **1,143 %** |
| Stellen | 365 | 371 | 43 | **479** |
| Brücken | 1 | 1 | 0 | 0 |
| Voxel ξ < 3 mm | 0,778 % | | 0,102 % | **0,712 %** |
| dünne Voxel | 1.251 | | 202 | **1.133** |
| c binär | 8,7384 | 8,74 | 9,2670 (+6,05 %) | **9,1502 (+4,71 %)** |
| Grau ξ | 3,65 % | | 1,93 % | 2,19 % |

- Der Vollauf liegt bei den dünnen Stellen auf dem Niveau von v0 und **nicht** auf dem des Abgleichs: Netzanteil 1,143 %
  gegen 0,717 % (v0, +59 %) und 0,0605 % (Abgleich, das 18,9-fache); Stellen 479 gegen 365 (+31 %) und 43 (das
  11,1-fache); Voxel ξ < 3 mm 0,712 % gegen 0,778 % (v0, −8,5 %) und 0,102 % (Abgleich).
- Die Zahl dünner Voxel ist schon bei Iteration 49 hoch (1.507) und fällt dann nur langsam auf 1.133. Im Abgleich war sie
  von Iteration 74 an durchgehend 175 bis 239; bei v0 (Abgleich) 1.012 bis 1.265.
- Die Brücke ist auch im Vollauf weg (0).
- Der Preis in c binär ist mit +4,71 % kleiner als im Abgleich (+6,05 %), die dünnen Stellen sind aber nicht beseitigt:
  weniger Preis, weniger Wirkung.
- Die Entwürfe unterscheiden sich stark: Gegenüber v0 sind 17,60 % der aktiven Voxel verschieden (47.608), IoU 0,699;
  gegenüber dem Abgleich-b1n 15,41 % (41.689), IoU 0,732. (Abgleich-b1n gegen v0: 9,29 %, IoU 0,829.)
- Das dilatierte Volumen am Ende ist in beiden gleich (V_dil exakt 0,5697 gegen 0,5679, V*_dil 0,5680 gegen 0,5677,
  V ξ 0,5004 gegen 0,5001); die Strukturen sind trotzdem verschieden.

**Rechenaufwand** (Vollauf, 150 Iterationen):

| Fenster | s/It (Median) |
|---|---:|
| It. 0–9 | 22,6 |
| It. 0–49 | 28,3 |
| It. 50–149 | 25,5 |
| It. 100–149 | 24,1 |
| It. 140–149 | 23,4 |
| alle 150 | 26,2 (Mittel 27,1; min 21,8; max 42,3) |

CG-Schritte: Zustand Median 11 (max 26), Adjungierte Median 5 (max 18). Rückfälle 0. Spitze Kind 6,93 GB, System max
15,24 GB. Zum Vergleich It. 50–149: v0 34,0 s, b1n-Abgleich 32,3 s (v0 mit höherer Grundlast gemessen). Die erste
Zwischenbewertung (It. 24, grauer Entwurf, Voxelöffnung) dauerte 574 s, die späteren 76 bis 78 s; die Endbewertung mit
Netz 166 s.

**Festigkeit** (Nachauswertung am binarisierten Endentwurf, `pruefe_festigkeit`): Auslastung Stufe „mittel“ 0,0491
(Element 252774, (16,5; 4,5; 60,5) mm), „niedrig“ 0,0558, „hoch“ 0,0477. `schleifenauslastung` grau 0,0551, binär 0,0519.
Die Bedingung wirkt am Ende nirgends (G 0,0746; Auslastung weit unter 1). Sie war nur in den Iterationen 50 und 75
transient über 1 (G 26,3 und 14,9).

### b) R_xy = 3 mm (3 Voxel), Fortsetzung ab Iteration 50, b1n, ero

| | v0 | b1n R = 5,12 mm | **b1n R = 3 mm** |
|---|---:|---:|---:|
| Netz < 3 mm | 0,717 % | 0,0605 % | **0,6202 %** |
| Stellen | 365 | 43 | **307** |
| Brücken | 1 | 0 | 0 |
| Voxel ξ < 3 mm | 0,778 % | 0,102 % | **0,449 %** |
| Voxel ξ < 2,5 mm | 0,719 % | 0,084 % | 0,390 % |
| dünne Voxel | 1.251 | 202 | 699 |
| c binär | 8,7384 | 9,2670 (+6,05 %) | **9,0035 (+3,03 %)** |
| Grau ξ | 3,65 % | 1,93 % | 1,55 % |
| Schwelle | 0,4776 | 0,4771 | 0,5000 |
| s/It (Median, It. 50–149) | 34,0 | 32,3 | **29,8** |
| s/It (It. 140–149) | 27,0 | 24,1 | 26,4 |
| CG Zustand / adj. (Median, max) | 19 / 7 (27 / 22) | 19,5 / 8 (53 / 42) | 16,5 / 7 (54 / 35) |
| Schleife `lauf_s` | 3.922 s | 3.861 s | 3.478 s |
| Auslastung mittel (binär) | 0,0471 | 0,0526 | 0,0482 |
| Auslastung niedrig (binär) | 0,0540 | 0,0586 | 0,0665 |
| G am Ende | 0,0474 | 0,0668 | 0,0517 |

Verlauf R = 3 mm (c binär / Voxel ξ < 3 mm / dünne Voxel; Schwelle 0,5): It. 74: 9,0095 / 0,398 % / 657; It. 99: 9,0280 /
0,460 % / 734; It. 124: 9,0080 / 0,455 % / 706; Ende 9,0035 / 0,449 % / 699. Zum Vergleich: v0 8,8352 / 0,631 % / 1.012 →
8,7384 / 0,778 % / 1.251; b1n R = 5,12: 9,1631 / 0,088 % / 175 → 9,2670 / 0,102 % / 202.

- **R = 3 mm beseitigt die dünnen Stellen nicht**: Netzanteil 0,6202 % (v0 −13,5 %), Stellen 307 (v0 −15,9 %),
  Voxel ξ < 3 mm −42 % gegen v0. Mit R = 5,12 mm sind es −91,6 % (Netz), −88,2 % (Stellen), −86,9 % (Voxel). Der
  Netzanteil bei R = 3 mm ist das 10,3-fache, die Stellenzahl das 7,1-fache des Laufs mit R = 5,12 mm.
- Die Brücke ist auch bei R = 3 mm weg (0).
- R = 3 mm kostet weniger: c binär +3,03 % statt +6,05 % gegen v0; Median 29,8 s statt 32,3 s je Iteration (−7,7 %); im
  eingeschwungenen Zustand (It. 140–149) dagegen 26,4 s gegen 24,1 s. CG-Schritte gleich oder etwas weniger.
- Ausschlag in diesem Lauf: erster Schritt (It. 50) c = 20,87, G = 0,71; Nachführung bei It. 60 (V*_dil 0,6268 → 0,5447)
  c = 8,92 → 22,52 bei It. 63 (G 0,515), um den Faktor 2,5. Beim Lauf mit R = 5,12 mm waren es 9,52 → 183,86 (G 5,26)
  und 1954 im ersten Schritt. G blieb bei R = 3 mm unter 1.
- Struktur: gegenüber v0 6,20 % der aktiven Voxel verschieden (16.773), IoU 0,883; gegenüber b1n R = 5,12 mm 7,35 %
  (19.896), IoU 0,863; gegenüber dem Vollauf 15,86 % (42.899), IoU 0,726.
- Auslastung „niedrig“ (Schub) hat bei R = 3 mm ihr Maximum an einer anderen Stelle ((136,5; 0,5; 48,5) mm, 0,0665) als
  in v0 ((9,5; 12,5; 8,5) mm, 0,0540), b1n ((15,5; 7,5; 55,5) mm, 0,0586) und im Vollauf ((15,5; 8,5; 55,5) mm, 0,0558). Ursache nicht untersucht.
- Die Verteilung der kleinsten Wanddicken ist aus der Prüfung **nicht** ablesbar; `abgleich.jsonl` enthält nur die
  Anteile bei 3,0 und 2,5 mm und die Zahl dünner Voxel.
- Antwort: R = 3 mm (3 Voxel) reicht in dieser Fortsetzung **nicht**. Ob ein Zwischenwert (z. B. 4 mm) genügt, ist nicht
  gemessen.

### c) Befund

**Gemessen** (je ein Lauf, deterministisch):

- Der Vollauf b1n von Iteration 0 erreicht die Qualität des Abgleichs-b1n **nicht**: Netz unter 3 mm 1,143 % / 479
  Stellen gegen 0,0605 % / 43; auch v0 ist mit 0,717 % / 365 besser. c binär +4,71 % gegen v0 (Abgleich +6,05 %).
  Die Brücke ist weg. Die Qualität, die der Abgleichslauf zeigte, ist daher **nicht** auf den Vollauf übertragbar.
- Die Ausschläge liegen im Vollauf bei den β-Wechseln: It. 25 (c bis 25,8), It. 50 (c 675, G 26,3), It. 75 (c 272,
  G 14,9), jeweils innerhalb weniger Iterationen abgeklungen (It. 50: 3, It. 75: 7, It. 25: c wieder bei 11,14 in It. 35); nicht bei den Nachführungen von V*_dil. Bei β 8 → 16 (It. 100)
  kein Ausschlag.
- Im Abgleichlauf (Start mit β = 4) war schon der erste Schritt bei c = 1954,5, G = 65,9 (mit R = 3 mm: 20,87, G 0,71).
- R = 3 mm beseitigt die dünnen Stellen kaum (Netz 0,62 % / 307 gegen v0 0,717 % / 365), kostet aber nur +3,03 % in
  c binär und ist im Median 7,7 % schneller als R = 5,12 mm.
- Zeit je Iteration im Vollauf 26,2 s (Median), eingeschwungen 23,4 s, nicht langsamer als im Abgleich (24,1 s).

**Was nicht mehr unbesehen gilt** (der alte Abschnitt „Mindestgröße: Abgleich von Variante B bei 1 mm“ bleibt
unverändert):

- „Die Übertragung auf Vollläufe von Iteration 0 an“ war dort als **[A]** vorgemerkt (Befund-Abschnitt, „[A], bleiben
  stehen“). Sie ist für die Wirkung auf dünne Stellen **widerlegt**: Der Vollauf liefert 1,143 % / 479 statt 0,0605 % / 43.
  Die Zeile „B wirkt bei 1 mm wie bei 2 mm: Netzanteil −86 % bzw. −92 %“ gilt nur für die **Fortsetzung ab dem
  v0-Checkpoint**, nicht für den Vollauf.
- „Die Ursache [des Ausschlags nach It. 60] ist wahrscheinlich die Fortsetzung eines Zustands mit 19 % Grauanteil …
  ein Vollauf zeigt den Ausschlag womöglich nicht“: Im Vollauf gibt es **keinen** Ausschlag bei der Nachführung It. 60;
  dafür gibt es Ausschläge bei den β-Wechseln (It. 25, 50, 75). Der Abgleichlauf hatte außerdem schon im ersten Schritt
  c = 1954 / G = 65,9 (fehlt im alten Abschnitt).
- „c binär +6,05 % (b1n)“ und „Netzanteil −91,6 %“ sind Werte der Fortsetzung; der Vollauf hat +4,71 % und +59 % gegen v0.
- Offener Punkt R_xy im alten Abschnitt: **beantwortet für die Fortsetzung**: R = 3 mm wirkt kaum (siehe b). Die
  Konzeptformel R_xy = d_min/0,59 (= 5,1 mm bei d_min = 3 mm) bleibt vorerst, weil der Vollauf selbst mit R = 5,12 mm die
  dünnen Stellen nicht beseitigt; eine Berichtigung mit Zahl ist erst nach Klärung der Vollauf-Frage sinnvoll.
- „Festigkeitsbedingung nirgends aktiv (G ≤ 0,067)“ gilt für die Endzustände. Zwischendurch war G in den
  Ausschlägen über 1 (Vollauf It. 50, 75; Abgleich It. 50, 51, 63).

**[A], bleiben stehen (nicht geprüft):**

- **Hypothese zur Schranken-Initialisierung:** Im Abgleich war V*_dil am v0-Checkpoint auf 0,6562 gesetzt (R = 3 mm:
  0,6268) und wurde bei It. 60 auf 0,5557 (0,5447) **gestaucht**; diese Stauchung hat im Abgleich möglicherweise die
  dünnen Stellen beseitigt und zugleich den Ausschlag erzeugt. Im Vollauf war V*_dil von Anfang an eng (0,5516 bei
  It. 0, danach 0,53 bis 0,58), es gab keine Stauchung. Gegen eine reine Schrankenwirkung spricht, dass das
  dilatierte Volumen am Ende in beiden Läufen gleich ist (0,5697 gegen 0,5679). Ein Test (V*_dil im Vollauf zunächst
  weit setzen und bei It. 60 stauchen) wurde **nicht** gemacht.
- Ob die Ausschläge bei den β-Wechseln mit kleineren β-Stufen, einer Bewegungsgrenze nach dem Wechsel oder einer
  Dämpfung vermieden werden, ist nicht untersucht (Vorschlag unten).
- Ob die Ergebnisse (Vollauf 1,143 %, R = 3 mm 0,62 %) mit anderen Schwellen, β-Stufen oder R-Werten (z. B. 4 mm,
  6 mm) anders ausfallen: nicht gemessen. Je Konfiguration ein Lauf; Signifikanz nicht geprüft.
- Übertragbarkeit auf andere Bauteile; Zeiten von v0 bei höherer Grundlast.

### d) Entscheidungsgrundlage für den Einbau (Vorschläge, nichts umgesetzt)

- **Ausschlag:** Als Problem für b1n nur dort, wo die Festigkeitsbedingung bindet (G stieg auf 26 und 15). Vorschlag:
  Warnung, wenn c eine Iteration lang um mehr als das Fünffache springt; am β-Wechsel kleinere Schritte (z. B. β ×
  √2) oder die Bewegungsgrenze der MMA für ein bis zwei Iterationen verkleinern. Beides ungetestet; nur als Vorschlag.
- **R_xy:** keine Änderung der Formel allein aus diesen Läufen. Gemessen: R = 5,12 mm wirkt in der Fortsetzung stark
  (−92 % Netzanteil), R = 3 mm kaum (−14 %). Für den Vollauf sind beide ungenügend oder nicht gemessen.
- **Offen vor dem Einbau von b1n:** (i) Warum die Fortsetzung viel besser abschneidet als der Vollauf (Test:
  Schranken-Stauchung, siehe oben). (ii) Ob b1n im Vollauf mit größerem R, anderen Schwellen oder β-Stufen die
  dünnen Stellen beseitigt. (iii) Ob ein Einbau als „Fortsetzung ab Zwischenzustand“ (zuerst v0, später b1n) ein
  gangbarer Weg wäre; das ist ein Verfahren, das Zahlen aus dem Abgleich benutzt, im Vollauf aber nicht erprobt ist.

### Durchsicht

1. **Analyse.** *Gemessen:* alle Zahlen oben (abgleich.jsonl je Lauf, Nachauswertung). *[A], bleiben stehen:* die
   Hypothese zur Schranken-Initialisierung, die Wirkung der β-Wechsel als Ursache, andere R-Werte, Schwellen und β-Stufen,
   Signifikanz (ein Lauf je Konfiguration). *Gilt nicht mehr unbesehen:* die Übertragung des Abgleichs auf den Vollauf
   (widerlegt für die dünnen Stellen), die Deutung des Ausschlags bei It. 60 und der erste Schritt c = 1954 im Abgleich
   (siehe „Was nicht mehr unbesehen gilt“).
2. **Aufräumen.** Spike unverändert, bleibt als Reproduktionsmessung (beide Läufe mit demselben Spike gemacht). Die
   Scratchpad-Skripte (`auswerten_voll.py`, `nachauswertung_voll.py`, `zeige_it.py`, `zwischen_zeigen.py`,
   `voll_r3.ps1`) und die Rohdaten unter `scratchpad\abgleich_voll` und `abgleich_r3` (JSONL, Checkpoints, `x_ende.npy`) gehen
   verloren, die Zahlen stehen hier. Keine überholten Abschnitte geändert: der alte Abschnitt bleibt, dieser verweist
   darauf.
3. **Optimierung.** Keine (nichts geändert; Laufzeiten stehen oben).
4. **Richtigkeit.** Spike und Produktcode unverändert; beide Läufe Rückgabewert 0, Wache ohne Abbruch, Rückfälle 0. Alle Zahlen
   aus den JSONL-Dateien bzw. aus `nachauswertung_voll.log`; Prozentwerte und Verhältnisse gerechnet (c binär gegen
   v0 8,7384). `pytest`, `ruff` nicht gelaufen, weil kein Code geändert wurde. Keine Konzeptänderung; die Berichtigung von
   R_xy = d_min/0,59 steht weiter aus.

## Mindestgröße: Ursachen der Abweichung im Vollauf (2-mm-Vollläufe, Messung, 04.11.2026)

Anlass: Im Abschnitt „Mindestgröße: Vollauf b1n und R_xy = 3 mm bei 1 mm“ (04.11.2026) erreicht der Vollauf b1n von Iteration 0 die
Qualität des Abgleichs (Fortsetzung ab Iteration 50) nicht (Netz < 3 mm 1,143 % / 479 Stellen gegen 0,0605 % / 43; v0 0,717 % / 365).
Offen war, ob Variante, Festigkeitsbedingung oder Auflösung die Abweichung erklären. Hier werden diese Unterschiede bei 2 mm in
billigen Vollläufen getrennt (je rund 7 bis 10 min). Spike `spikes/mindestgroesse_abgleich.py` (Commit 27d9ff2), **unverändert**;
Produktcode und Konzept unverändert. Beispielbauteil `examples\.lauf_claude.yaml`, 2 mm (78 × 15 × 40, 31.764 aktive Elemente),
Interpreter `so`, Läufe nacheinander als ein Hintergrundjob, die Speicherwache (21 GB System) hat nie ausgelöst (Spitze Kind 1,43 GB,
System max 10,6 GB), Rückfälle in allen Läufen 0, Rückgabewert 0. Alle Zahlen stammen aus `abgleich.jsonl` je Lauf (Scratchpad-Skripte
`auswerten_ursache.py`, `iou_ursache.py`), nichts geschätzt.

### Aufruf

`--festigkeit aus` ist mit v0, b1 und b1n und `--start grund` zulässig (abgelehnt wird nur v0 mit `ero`, `Einstellung.__post_init__`).
Alle Läufe mit `--h 2.0 --start grund --iterationen 150 --beta-ende 16 --zwischen 25 --schlank --gc`, R_xy = 5,1213 mm (Produkt), Schwellen
0,75 / 0,5 / 0,25, β-Stufung wie im Produkt (β = 1, 2 ab It. 25, 4 ab 50, 8 ab 75, 16 ab 100):

```powershell
$py = "C:\Users\<user>\miniforge3\envs\so\python.exe"
# je Lauf: --variante / --festigkeit / ggf. --r-xy, Ausgabe $sp\ursache_2mm\<name>
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 2.0 --variante b1n --start grund --iterationen 150 --beta-ende 16 --festigkeit aus --zwischen 25 --schlank --gc --ausgabe "$sp\ursache_2mm\L3_b1n_aus"
```

| Lauf | Variante | Festigkeit | R_xy | Wandzeit |
|---|---|---|---|---|
| L1 | v0 | mittel (Produkt) | 5,12 mm | 472 s |
| L1b | v0 | aus | 5,12 mm | 410 s |
| L2 | b1 | aus | 5,12 mm | 499 s |
| L3 | b1n | aus | 5,12 mm | 435 s |
| L4 | b1n | ero | 5,12 mm | 528 s |
| L5 | b1 | ero | 5,12 mm | 586 s |
| L6 | b1n | aus | 3,0 mm | 436 s |

### Ergebnis, Endwerte (Iteration 150)

Netz unter 3 mm: Anteil der Netzfläche und Zahl der Stellen aus `finde_duenne_stellen`; Voxel ξ: Anteil der Materialvoxel mit gedruckter
Dichte ξ in einer Wand unter der Grenze (Voxelöffnung wie `spikes/beanstandungen.py`); c binär: scharfe Lösung am Entwurf mit der
Produktschwelle (Bisektion, hier 0,488 bis 0,499); c Kette: letzte Iteration der Schleife.

| Lauf | Netz < 3 mm | Stellen | Brücken | Voxel ξ < 3 mm | Voxel ξ < 2,5 mm | dünne Voxel | c Kette | c binär | V ξ | Grau ξ | s/It (Median) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| L1 v0, mittel | 1,011 % | 349 | 1 | 1,256 % | 1,183 % | 253 | 8,3896 | 8,4562 | 0,5000 | 1,07 % | 2,31 |
| L1b v0, aus | **1,020 %** | **293** | 2 | 1,223 % | 1,166 % | 237 | 8,3934 | 8,4592 | 0,5000 | 1,08 % | 1,87 |
| L2 b1, aus | **0,088 %** | **51** | 0 | 0,551 % | 0,416 % | 160 | 8,9071 | 8,5813 | 0,5002 | 4,69 % | 2,50 |
| L3 b1n, aus | 0,179 % | 136 | 0 | 0,653 % | 0,501 % | 169 | 8,8976 | 8,5680 | 0,5001 | 4,80 % | 2,06 |
| L4 b1n, ero | 0,170 % | 128 | 0 | 0,613 % | 0,476 % | 164 | 8,8958 | 8,5732 | 0,5003 | 4,78 % | 2,66 |
| L5 b1, ero | 0,095 % | 61 | 0 | 0,569 % | 0,431 % | 164 | 8,9139 | 8,5849 | 0,5002 | 4,70 % | 3,08 |
| L6 b1n, aus, R = 3 mm | 1,270 % | 420 | 2 | 1,413 % | 1,345 % | 282 | 8,5607 | 8,6307 | 0,5003 | 0,37 % | 2,04 |

Vergleich mit den Referenzen:

| | Netz < 3 mm | Stellen |
|---|---:|---:|
| 2 mm v0, Spike `mindestgroesse_vorschlag` (Referenz) | 1,020 % | 293 |
| 2 mm b1, Spike `mindestgroesse_vorschlag` (Referenz) | 0,088 % | 51 |
| 2 mm L1b v0 aus (hier) | 1,020 % | 293 |
| 2 mm L2 b1 aus (hier) | 0,088 % | 51 |
| 1 mm v0 (Abgleich) | 0,717 % | 365 |
| 1 mm b1n Abgleich (Fortsetzung ab It. 50) | 0,0605 % | 43 |
| 1 mm b1n Vollauf (ab It. 0, ero) | 1,143 % | 479 |

- **L2 und L1b reproduzieren die Referenz aus dem Spike `mindestgroesse_vorschlag` bis auf die letzte Stelle** (Netz 0,0879 % / 51 Stellen,
  c Kette 8,9071, c binär 8,5813, Voxel ξ < 3 mm 0,551 %; v0 1,020 % / 293, 2 Brücken, c 8,3934 / 8,4592). Der Spike
  `mindestgroesse_abgleich` ist mit dem älteren bei 2 mm also bitnah gleich.
- Gegenüber v0 aus (L1b): Netzanteil L2 −91,4 %, L3 −82,5 %, L4 −83,3 % (gegen L1 −83,2 %), L5 −90,7 % (gegen L1 −90,6 %), L6 +24,5 %.
  Stellen: L2 −82,6 %, L3 −53,6 %, L4 −56,3 % (gegen L1 −63,3 %), L5 −79,2 % (gegen L1 −82,5 %), L6 +43,3 %. Brücken: 0 in allen vier
  robusten Läufen mit R = 5,12 mm, 2 in L6.
- c binär gegen v0 (gleiche Festigkeit): L2 +1,44 %, L3 +1,29 %, L4 +1,38 % (gegen L1), L5 +1,52 % (gegen L1), L6 +2,03 %. Dagegen c Kette
  +6,0 % bis +6,3 % bei den vier Läufen mit R = 5,12 mm (Grauanteil ξ 4,7 bis 4,8 % gegen 1,1 %).
- Entwurfsunterschied (Anteil der aktiven Elemente mit verschiedener Einstufung bei der Schwelle 0,5): v0 mittel gegen v0 aus 1,78 % (IoU 0,965);
  L2 gegen L3 (b1 gegen b1n, aus) 4,07 % (0,921); L4 gegen L5 (b1n gegen b1, ero) 4,13 % (0,920); L3 gegen L4 (b1n, aus gegen ero) 1,51 % (0,970);
  L2 gegen L5 (b1, aus gegen ero) 1,81 % (0,964); v0 aus gegen L2 11,31 % (0,796), gegen L3 10,95 % (0,801), gegen L6 8,53 % (0,843).

### Ausschläge und Nachführungen

Größtes c in den 12 Iterationen ab dem β-Wechsel gegenüber c der Iteration davor, in Klammern Iteration des Maximums; G = größte
Festigkeitskennzahl im selben Fenster (nur L1, L4, L5).

| Lauf | It. 25 (β 1 → 2) | It. 50 (2 → 4) | It. 75 (4 → 8) | It. 100 (8 → 16) | max G im Lauf |
|---|---|---|---|---|---|
| L1 v0, mittel | × 0,98 | × 0,94 | × 0,93 | × 0,97 | 0,066 |
| L1b v0, aus | × 0,98 | × 0,94 | × 0,93 | × 0,97 | – |
| L2 b1, aus | **× 1,67** (17,79, It. 26; 8 It. bis ≤ 1,1 c) | × 1,09 | × 1,14 | × 1,05 (It. 111) | – |
| L3 b1n, aus | **× 1,78** (19,43, It. 26; 7 It.) | × 1,10 | × 1,16 | × 1,02 (It. 111) | – |
| L4 b1n, ero | **× 1,78** (19,45; 7 It.) | × 1,10 | × 1,11 | × 1,04 | 0,098 |
| L5 b1, ero | **× 1,67** (17,78; 8 It.) | × 1,08 | × 1,14 | × 1,00 | 0,084 |
| L6 b1n, aus, R = 3 mm | × 1,42 (14,37; 6 It.) | × 1,03 | × 0,98 | × 0,94 | – |

- Die robusten Läufe zeigen bei 2 mm **einen** deutlichen Ausschlag, bei β 1 → 2 (It. 25/26), c bis 19,4, in 6 bis 8 Iterationen abgeklungen; die
  Wechsel bei It. 50, 75 und 100 liegen bei × 1,0 bis × 1,16. v0 zeigt an den β-Wechseln **keinen** Anstieg (c fällt).
- Im 1-mm-Vollauf waren die Ausschläge viel größer (It. 50: c 675, G 26,3; It. 75: c 272, G 14,9). Bei 2 mm bleibt G in allen Läufen unter 0,1, die
  Festigkeit bindet nirgends, auch nicht vorübergehend.
- Nachführung von V*_dil alle 10 Iterationen: V*_dil beginnt bei 0,5519 (b1n) bzw. 0,5562 (b1) und liegt danach zwischen 0,5236 und 0,5902
  (R = 5,12 mm: 0,5263 bis 0,5902; R = 3 mm: 0,5236 bis 0,5519). Der Anstieg von c an den Nachführungen bei It. 10 (robust × 1,34, Fenster 5 bis 6 Iterationen), 20 (× 1,17 bis × 1,24), 30 und 40 (× 1,07
  bis × 1,13) zeigt auch **v0** (× 1,25, × 1,23, × 1,07, × 1,03 am selben Ort, Kontrolle L1b): Er fällt mit den Stufungen von p (1 → 1,5 bei It. 10,
  → 2,0 bei It. 20; im Protokoll von L1b gemessen, c 8,08 → 10,09 bzw. 9,82 → 11,92) zusammen, nicht mit der Schranke. Spezifisch für die robusten Läufe ist nur der etwas stärkere Anstieg bei It. 110 (× 1,09 bis × 1,14, v0
  × 1,00), der mit dem β-Wechsel bei It. 100 zusammenhängen kann [A].
- Einen Ausschlag wie im Abgleich bei 1 mm (c 1954 im ersten Schritt, 184 bei It. 63) gab es bei 2 mm nicht; er trat bisher nur in der Fortsetzung auf (Vollläufe bei 1 und 2 mm zeigen ihn nicht).
- Bei It. 24 ist c binär in L6 nutzlos (24.903,8; Ursache nicht untersucht, vermutlich ein nicht tragender binarisierter Zwischenzustand [A]); ab It. 49 8,60.

### Rechenaufwand (2 mm, Median je Iteration)

| Lauf | s/It | gegen v0 gleicher Festigkeit | CG Zustand (Median / max) | CG adjungiert (Median / max) |
|---|---:|---:|---|---|
| L1 v0, mittel | 2,31 | – | 7 / 11 | 4 / 8 |
| L1b v0, aus | 1,87 | – | 7 / 11 | 0 / 0 |
| L2 b1, aus | 2,50 | +34 % | 9 / 15 | 0 / 0 |
| L3 b1n, aus | 2,06 | +10 % | 8 / 15 | 0 / 0 |
| L4 b1n, ero | 2,66 | +15 % | 8 / 15 | 6 / 13 |
| L5 b1, ero | 3,08 | +33 % | 8 / 15 | 6 / 12 |
| L6 b1n, aus, R = 3 mm | 2,04 | +9 % | 8 / 18 | 0 / 0 |

Die Zeiten kommen von einem Rechner mit rund 9 GB Grundlast; ein Lauf je Konfiguration. Die Aufschläge (+34 % für b1, +10 % für b1n) entsprechen
der Abschätzung im Vorschlag (+34 % für b1), die Näherung b1n kostet bei 2 mm +10 %.

### Befund

**Gemessen** (je ein Lauf, deterministisch; die Reproduktion von L1b und L2 gegen den älteren Spike zeigt, dass der Weg wiederholbar ist):

1. **b1n wirkt bei 2 mm vom Vollauf an, ohne Festigkeitsbedingung wie mit** (L3: Netz −82,5 %, Stellen −53,6 %; L4 −83,3 % / −56,3 %), etwas
   schwächer als b1 (L2: −91,4 % / −82,6 %). Die Ordnung b1 besser als b1n zeigt sich in beiden Festigkeitseinstellungen (L2 gegen L3, L5 gegen L4).
2. **Die Festigkeitsbedingung am erodierten Entwurf ändert die Wirkung bei 2 mm nicht**: b1n 0,179 % / 136 (aus) gegen 0,170 % / 128 (ero), b1
   0,088 % / 51 gegen 0,095 % / 61. Die Richtung der Änderung ist uneinheitlich (b1n besser, b1 schlechter); die Entwürfe unterscheiden sich um 1,5 bis
   1,8 % der Elemente. Die Bedingung bindet dabei nirgends (G ≤ 0,098), sie kostet in beiden Varianten rund +0,6 s je Iteration.
3. **R = 3 mm (1,5 Voxel) hebt die Wirkung bei 2 mm vollständig auf** (L6: 1,270 % / 420 Stellen / 2 Brücken, schlechter als v0 aus mit 1,020 % / 293), bei
   c binär +2,03 %. Das stimmt mit dem früheren b2 (R = d_min = 3 mm, 1,201 % / 404) überein.
4. **Keiner dieser drei Unterschiede reproduziert die Abweichung des 1-mm-Vollaufs**: Eine Variante b1n mit Festigkeit ero, von Iteration 0 an, mit R = 5,12 mm,
   liefert bei 2 mm 0,170 % / 128 (−83 % gegen v0), bei 1 mm dagegen 1,143 % / 479 (+59 % gegen v0).
5. Die Ausschläge an den β-Wechseln der robusten Läufe sind bei 2 mm klein (höchstens × 1,78, G < 0,1); die des 1-mm-Vollaufs (c 675, G 26) nicht
   reproduziert.
6. c binär kostet bei 2 mm +1,3 bis +1,5 % (1 mm Vollauf: +4,7 %, Abgleich: +6,1 %); Grau ξ 4,7 bis 4,8 % (1 mm Vollauf 2,19 %).

**[A], bleiben stehen (nicht geprüft):**

- **Auflösung als Ursache der 1-mm-Abweichung**: nur durch Läufe bei anderer Voxelkante prüfbar, hier nicht möglich. Bei 2 mm sind R = 5,12 mm 2,6 Voxel und
  d_min = 3 mm 1,5 Voxel; bei 1 mm 5,1 und 3. Die Grenze „Netz < 3 mm“ trifft bei 2 mm nur Ein-Voxel-Wände (2 mm), bei 1 mm Wände aus ein und
  zwei Voxeln. Die Prüfgröße ist also bei beiden Auflösungen **nicht gleich streng**; ein Vergleich der Prozentwerte zwischen 1 und 2 mm ist nur grob.
- **Festigkeit am 1-mm-Bauteil**: bei 2 mm bindet sie nie (G ≤ 0,098), bei 1 mm war sie in den Ausschlägen vorübergehend über 1 (G 26 und 15). Die
  2-mm-Läufe können nicht sagen, ob diese Bindung am 1-mm-Ergebnis beteiligt ist (Test: 1-mm-Vollauf b1n mit `--festigkeit aus`, unten).
- **Schranken-Hypothese** (V*_dil im Abgleich zunächst auf 0,6562 gesetzt, bei It. 60 auf 0,5557 gestaucht): bei 2 mm braucht die Wirkung
  **keine** Stauchung (V*_dil beginnt bei 0,552 und bleibt zwischen 0,52 und 0,59; die Wirkung ist trotzdem da). Das widerlegt die Hypothese für 2 mm, **nicht**
  für 1 mm. Der Spike hat keine Option für die Anfangsschranke; der Test wurde nicht gemacht.
- Signifikanz: ein Lauf je Konfiguration, kein Streuungsmaß. Der Unterschied b1 zu b1n (51 gegen 136 Stellen, in beiden Festigkeitsvarianten gleich gerichtet) ist
  wahrscheinlich systematisch, der zwischen aus und ero ist es nicht.
- Übertragbarkeit auf andere Bauteile; Wirkung auf die dünnen Stellen bei anderen Schwellen, β-Stufen oder R-Werten.

### Antworten

- **(a) Wirkt b1n von Iteration 0 bei 2 mm ohne Festigkeit wie b1?** Ja, aber schwächer: −82,5 % Netzanteil gegen −91,4 % (b1), Stellen −53,6 % gegen −82,6 %,
  Brücken 0, c binär +1,29 % gegen +1,44 %, Zeit +10 % gegen +34 %. (gemessen, ein Lauf je Variante; gleiche Ordnung in beiden Festigkeitseinstellungen)
- **(b) Verändert die Festigkeit am erodierten Entwurf die Wirkung?** Bei 2 mm nicht erkennbar (±8 %, uneinheitliche Richtung), und sie bindet nicht (G ≤ 0,098).
  Für das 1-mm-Bauteil, wo sie vorübergehend bindet, ist das **nicht** entschieden [A].
- **(c) Verschwindet die Wirkung durch die Auflösung (R = 3 mm bei 2 mm)?** Ja, vollständig (1,270 % / 420, schlechter als v0); das gilt für 1,5 Voxel
  Filterradius. Bei 1 mm (3 Voxel, Fortsetzung) war die Wirkung ebenfalls klein (−14 %), mit 5 Voxeln groß. Ein Zusammenhang R in Voxeln und Wirkung ist
  plausibel, erklärt aber den 1-mm-Vollauf nicht, denn der hatte 5 Voxel.
- **(d) Was folgt für die Abweichung im 1-mm-Vollauf?** Von den drei getesteten Unterschieden (Variante b1n gegen b1, Festigkeit ero gegen aus, Auflösung
  nach R in Voxeln) erklärt **keiner** die Abweichung bei 2 mm: b1n mit ero von Iteration 0 wirkt bei 2 mm. Die 2-mm-Läufe trennen die Ursache also nicht
  heraus, sie schließen aber aus, dass b1n von Iteration 0 oder die Festigkeit als solche die Wirkung verhindern (für die Festigkeit mit der Einschränkung
  oben). Übrig bleiben, alle [A] und nur bei 1 mm prüfbar: (i) die Bindung der Festigkeit und die großen Ausschläge bei den β-Wechseln (c 675, G 26), die bei 2 mm
  ausbleiben; (ii) die Auflösung der Prüfgröße (bei 1 mm zählen auch Zwei-Voxel-Wände); (iii) die Schrankenstauchung im Abgleich als Ursache der **guten**
  Fortsetzung. Die Reproduktion von L1b und L2 stützt, dass der Spike bei 2 mm dasselbe rechnet wie der ältere.

### Vorschlag für den nächsten Schritt (nichts umgesetzt)

1. **Ohne neuen Code, rund 85 min**: 1-mm-Vollauf b1n mit `--festigkeit aus` (gleiche Parameter wie der Vollauf, `--ausgabe` neu). Zeigt, ob die Festigkeit mit ihren
   Ausschlägen an der schlechten Qualität beteiligt ist. Gleicher Lauf mit `--festigkeit ero` hat 1,143 % / 479; liegt der Lauf ohne Festigkeit deutlich darunter,
   ist die Festigkeit die Ursache, liegt er gleich, entfällt sie.
2. **Opus baut eine Option für die Anfangsschranke** (siehe unten), dann 1-mm-Vollauf b1n mit zu weit gesetzter Anfangsschranke und Stauchung bei It. 60.
3. Ein Vollauf bei h = 1,5 mm (R_xy 3,4 Voxel) würde die Auflösungsfrage zwischen 2 und 1 mm stützen; ob das Beispielgitter bei 1,5 mm sauber aufgeht, ist nicht geprüft.

**Fehlende Spike-Option:** `--schranke-anfang WERT` und `--schranke-halten-bis ITERATION`. Beim ersten Aufruf von `_skala` (Funktionale `Volumen`, Gl. 13) wird
V*_dil auf WERT statt auf `ziel · V_dil / V_int` gesetzt und erst ab ITERATION (Zähler `aufrufe`, Takt 10) normal nachgeführt; damit ist die Stauchung des
Abgleichs im Vollauf nachstellbar. Nicht gebaut.

### Durchsicht

1. **Analyse.** *Gemessen:* alle Zahlen oben (sieben Läufe, 2 mm, `abgleich.jsonl`), die Reproduktion der Referenzwerte (L1b, L2) bis zur letzten angegebenen Stelle,
   die Entwurfsunterschiede. *[A], bleiben stehen:* Auflösung, Festigkeitsbindung und Schranke als Ursachen der 1-mm-Abweichung, Streuung/Signifikanz, andere
   Bauteile. *Gilt nicht mehr unbesehen:* die Deutung des Abschnitts „Vollauf b1n und R_xy = 3 mm bei 1 mm“, dass die Abweichung auf die Variante oder auf das
   Fehlen der Schrankenstauchung zurückgehen „könnte“, ist für 2 mm nicht haltbar (b1n von Iteration 0 wirkt, die Stauchung ist unnötig); für 1 mm bleibt
   sie offen. Ebenso: „Ausschläge bei den Nachführungen“ in den frühen Iterationen (It. 10, 20, 30, 40) gehören zu den p-Stufungen und zeigen auch v0.
2. **Aufräumen.** Spike unverändert, bleibt als Reproduktionsmessung. Rohdaten unter `scratchpad\ursache_2mm` (JSONL, `x_ende.npy`) und die Auswerteskripte gehen
   verloren, die Zahlen stehen hier. Keine alten Abschnitte geändert.
3. **Optimierung.** Keine (nichts geändert); Laufzeiten stehen oben.
4. **Richtigkeit.** Produktcode und Spike unverändert (`git diff --stat -- spikes` leer); alle sieben Läufe Rückgabewert 0, Wache ohne Abbruch, Rückfälle 0.
   Zahlen aus den JSONL; Prozentwerte gerechnet (Referenz L1b für aus, L1 für ero, in der Tabelle vermerkt). `pytest`, `ruff` nicht gelaufen, weil kein Code
   geändert wurde. Keine Konzeptänderung; die Berichtigung von R_xy = d_min/0,59 steht weiter aus.

## Mindestgröße: 1-mm-Vollauf b1n ohne Festigkeit (Messung, 04.11.2026)

Anlass: Der 1-mm-Vollauf b1n mit `--festigkeit ero` (Abschnitt „Mindestgröße: Vollauf b1n und R_xy = 3 mm bei 1 mm“) erreichte die Wirkung
des Abgleichs nicht (Netz < 3 mm 1,143 % / 479 Stellen gegen 0,0605 % / 43; v0 0,717 % / 365), mit großen Ausschlägen bei den β-Wechseln
(It. 50: c 675, G 26,3; It. 75: c 272, G 14,9). Die 2-mm-Läufe („Mindestgröße: Ursachen der Abweichung im Vollauf“) schlossen b1n von Iteration 0
und die Festigkeit als Ursache bei 2 mm aus, konnten die Festigkeit bei 1 mm aber nicht entscheiden, weil sie dort nie bindet. Hypothese **[A]**:
Bei 1 mm bindet die Festigkeit in den Ausschlägen vorübergehend (G über 1) und stört die Entwicklung. Test: derselbe Vollauf mit `--festigkeit aus`.
Entscheidungsregel vorab: deutlich unter 1,143 % = Festigkeitsbindung ist die Ursache; gleich = sie entfällt.

Spike `spikes/mindestgroesse_abgleich.py` (Commit 27d9ff2), **unverändert**; Produktcode und Konzept unverändert. Beispielbauteil
`examples\.lauf_claude.yaml`, 1 mm, 270.525 aktive Elemente, Interpreter `so`. Ein Lauf, allein auf dem Rechner bis auf einen anderen Agenten, der
parallel Spike-Code für Funktionsprüfungen bei 3 mm schrieb (Rechenlast von ihm nicht erfasst). Grundlast vor dem Start 8,84 GB (Vollauf ero: 8,96 GB),
System max 16,76 GB (ero: 15,24 GB), Spitze Kind 7,98 GB (ero: 6,93 GB); die Wache (21 GB) hat nicht ausgelöst, Rückgabewert 0, Rückfälle 0.
Alle Zahlen stammen aus `abgleich.jsonl` (`scratchpad\abgleich_voll_aus`), aus `vergleich_voll_aus.py` (Iteration für Iteration gegen
`scratchpad\abgleich_voll`) und aus der Nachauswertung (`nachauswertung_voll_aus.py`: `pruefe_festigkeit`, `schleifenauslastung`, Strukturvergleich); nichts geschätzt.

### Aufruf

```powershell
$py = "C:\Users\<user>\miniforge3\envs\so\python.exe"
$sp = "C:\Users\<user>\AppData\Local\Temp\claude\e--Projekte-strukturoptimierer\8bdde739-ceab-430c-aacb-6bfb1d5e01b3\scratchpad"
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1n --start grund --iterationen 150 --beta-ende 16 --festigkeit aus --zwischen 25 --schlank --gc --ausgabe "$sp\abgleich_voll_aus"
```

Gegenüber dem Vollauf ero ist **nur** `--festigkeit aus` anders (R_xy = 5,1213 mm, Schwellen 0,75 / 0,5 / 0,25, β-Ende 16, p- und β-Stufung wie im Produkt).
Wandzeit 4.564 s (ero: 5.173 s), Schleife 4.387 s (ero: 4.987 s).

### Ergebnis

Vergleich der Endwerte (Iteration 150, 1 mm):

| | v0 (Abgleich) | b1n Abgleich (ab It. 50) | b1n Vollauf **ero** | b1n Vollauf **aus** |
|---|---:|---:|---:|---:|
| Netz < 3 mm | 0,717 % | 0,0605 % | 1,143 % | **1,236 %** |
| Stellen | 365 | 43 | 479 | **500** |
| Brücken | 1 | 0 | 0 | 0 |
| Voxel ξ < 3 mm | 0,778 % | 0,102 % | 0,712 % | 0,720 % |
| Voxel ξ < 2,5 mm | 0,719 % | 0,084 % | 0,547 % | 0,552 % |
| dünne Voxel | 1.251 | 202 | 1.133 | 1.117 |
| c Kette | – | – | 9,1628 | 9,1675 |
| c binär | 8,7384 | 9,2670 (+6,05 %) | 9,1502 (+4,71 %) | **9,1617 (+4,84 %)** |
| V ξ | – | – | 0,50040 | 0,50036 |
| V_dil exakt / ohne Überhangfilter | – | – | 0,56968 / 0,56798 | 0,56960 / 0,56789 |
| Grau ξ | 3,65 % | 1,93 % | 2,19 % | 2,17 % |
| Schwelle (Bisektion der Netzerzeugung) | 0,4776 | 0,4771 | 0,4831 | 0,5000 |
| G am Ende | 0,0474 | 0,0668 | 0,0746 | – (Bedingung aus) |
| s/It (Median, alle 150 Iterationen) | – | – | 26,2 | **22,4** |
| s/It (Median, It. 50–149) | 34,0 | 32,3 | 25,5 | 21,7 |
| CG Zustand Median (max) / adjungiert Median (max) | 19 (27) / 7 (22) | 19,5 (53) / 8 (42) | 11 (26) / 5 (18) | 10,5 (24) / 0 (0) |
| IoU gegen v0 | 1 | 0,829 | 0,699 | 0,698 |
| IoU gegen b1n Abgleich | 0,829 | 1 | 0,732 | 0,731 |
| IoU gegen Vollauf ero | 0,699 | 0,732 | 1 | **0,991** |

Die Spalten v0 und b1n Abgleich stammen aus den Abschnitten „Abgleich von Variante B bei 1 mm“ und „Vollauf b1n und R_xy = 3 mm“ (Zeiten dort mit höherer
Grundlast, nur eingeschränkt vergleichbar). Netzprüfung: 500 Stellen in 159 s (ero: 164 s).

Zwischenstände (Schwelle 0,5, Voxelöffnung, ohne Netz), Vollauf aus gegen ero:

| It. | c binär aus / ero | Voxel ξ < 3 mm aus / ero | dünne Voxel aus / ero | Grau ξ aus / ero |
|---:|---|---|---|---|
| 24 | 10,0642 / 10,0642 | 2,077 % / 2,077 % | 3.164 / 3.164 | 0,446 / 0,446 |
| 49 | 8,9912 / 8,9921 | 0,949 % / 0,950 % | 1.505 / 1.507 | 0,209 / 0,209 |
| 74 | 9,1235 / 9,1168 | 0,913 % / 0,930 % | 1.424 / 1.452 | 0,129 / 0,129 |
| 99 | 9,1790 / 9,1815 | 0,832 % / 0,796 % | 1.288 / 1.232 | 0,059 / 0,059 |
| 124 | 9,1651 / 9,1692 | 0,771 % / 0,744 % | 1.199 / 1.165 | 0,023 / 0,023 |
| 150 | 9,1617 / 9,1502 | 0,720 % / 0,712 % | 1.117 / 1.133 | 0,022 / 0,022 |

Zum Vergleich der v0-Vorlauf des Abgleichs bei It. 50: 0,716 % / 1.119 dünne Voxel, danach b1n: It. 74 0,088 % / 175, It. 99 0,122 % / 239, Ende 0,102 % / 202.
Im Vollauf (ero wie aus) sind bei It. 49 schon 1.505 bis 1.507 dünne Voxel da und gehen bis zum Ende nur auf 1.117 bis 1.133 zurück.

Verlauf von c rund um die β-Wechsel (Iteration für Iteration; G nur im ero-Lauf berechnet):

| It. | Anlass | c aus | c ero | G ero | CG Zustand aus / ero |
|---:|---|---:|---:|---:|---|
| 24 | | 11,433 | 11,433 | 0,046 | 13 / 13 |
| **25** | β 1 → 2 | 18,689 | 18,689 | 0,192 | 18 / 18 |
| **26** | | **25,796** | **25,796** | 0,152 | 19 / 19 |
| 27 | | 17,891 | 17,891 | 0,084 | 19 / 19 |
| 28 | | 14,584 | 14,584 | 0,060 | 18 / 18 |
| 29 | | 13,312 | 13,312 | 0,055 | 17 / 17 |
| 49 | | 11,299 | 11,300 | 0,057 | 12 / 12 |
| **50** | β 2 → 4 und V*_dil 0,5403 → 0,5705 | **674,959** | **675,113** | **26,321** | 19 / 19 |
| 51 | | 47,839 | 21,448 | 0,782 | 23 / 23 |
| 52 | | 15,819 | 13,599 | 0,096 | 22 / 21 |
| 53 | | 13,107 | 12,391 | 0,072 | 19 / 18 |
| 55 | | 11,896 | 11,833 | 0,075 | 16 / 16 |
| 74 | | 11,589 | 11,595 | 0,070 | 11 / 9 |
| **75** | β 4 → 8 (V*_dil unverändert 0,5646) | **61,014** | **272,303** | **14,940** | 17 / 15 |
| 76 | | 13,205 | 13,182 | 0,110 | 24 / 26 |
| 77 | | 12,029 | 12,053 | 0,083 | 19 / 18 |
| 99 | | 11,343 | 11,355 | 0,072 | 8 / 8 |
| **100** | β 8 → 16 (V*_dil 0,5715 → 0,5688) | 11,162 | 11,188 | 0,070 | 17 / 17 |

- Größtes c im Lauf 674,96 bei It. 50. Iterationen mit c > 20: 26, 50, 51, 75 (im ero-Lauf dieselben; dort außerdem G über 1 in It. 50 und 75).
- Verhältnis zu c der Iteration davor: It. 25/26 ×2,26 (25,80 / 11,43), It. 50 ×59,7, It. 75 ×5,27, It. 100 ×0,98.
- Abklingen auf höchstens 1,1 × c vorher: It. 50 nach 4 Iterationen (c 12,16 bei It. 54), It. 75 nach 2 Iterationen (12,03 bei It. 77).
- Nachführungen von V*_dil: kein Ausschlag (c bei It. 60: 11,59; It. 80: 11,78; It. 90: 11,23).
- **Abweichung der beiden Läufe voneinander:** relative Abweichung von c aus gegen ero höchstens 2,2e-6 in It. 0 bis 24 und 1,2e-4 in It. 0 bis 49; in It. 50 2,3e-4;
  danach höchstens 1,4e-2 (It. 54 bis 74) bzw. 2,3e-3 (It. 78 bis 149), außer in den Iterationen 51 bis 53 (größte relative Abweichung 1,23 bei It. 51, c 47,8 gegen 21,4) und 75 bis 77 (0,78 bei It. 75, c 61,0 gegen 272,3).

### Festigkeit am Ende (Nachauswertung am binarisierten Endentwurf)

| | ero | aus |
|---|---:|---:|
| Auslastung „mittel“ | 0,0491 (Element 252774, (16,5; 4,5; 60,5) mm) | 0,0491 (Element 252774, dieselbe Stelle) |
| Auslastung „niedrig“ (Schub) | 0,0558 (232730, (15,5; 8,5; 55,5) mm) | 0,0559 (232271, (15,5; 5,5; 55,5) mm) |
| Auslastung „hoch“ | 0,0477 | 0,0477 |
| `schleifenauslastung` grau / binär | 0,0551 / 0,0519 | 0,0560 / 0,0628 |

Auch ohne die Bedingung liegt die Auslastung des Endentwurfs bei höchstens 0,063; die Bedingung würde dort nirgends binden.

### Befund

**Gemessen** (ein Lauf, deterministisch):

1. **Der Vollauf ohne Festigkeit liegt nicht niedriger, sondern etwas höher als mit ihr**: Netz < 3 mm 1,236 % / 500 Stellen gegen 1,143 % / 479 (+8,1 % bzw. +4,4 %), gegen
   v0 +72 % bzw. +37 %, gegen den Abgleich (0,0605 % / 43) das 20,4-fache bzw. 11,6-fache. Nach der vorab festgelegten Regel („gleich“) **entfällt** die Festigkeitsbindung als Ursache.
   Der Unterschied von +8 % liegt in der Größenordnung dessen, was bei 2 mm zwischen aus und ero gemessen wurde (b1n 0,179 % / 136 gegen 0,170 % / 128, b1 0,088 % gegen 0,095 %, uneinheitliche Richtung).
2. **Die beiden Entwürfe sind fast gleich**: 0,44 % der aktiven Elemente verschieden (1.199), IoU 0,991 (trotz verschiedener Binarisierungsschwelle 0,5000 gegen 0,4831).
   Gegen v0 beide IoU 0,70, gegen den Abgleich-b1n 0,73. Der Weg bis It. 49 ist bis auf 1,2e-4 (relativ in c) derselbe.
3. **Die Ausschläge bei den β-Wechseln gibt es ohne Festigkeit** und sie sind nicht kleiner: It. 25/26 (c 25,80) und It. 50 (c 674,96) praktisch gleich wie mit Festigkeit (675,11),
   It. 75 61,0 (mit Festigkeit 272,3), It. 51 47,8 (21,4). Mit Festigkeit ist der Ausschlag also bei It. 75 größer, bei It. 51 kleiner; eine einheitliche Wirkung der Festigkeit
   auf die Ausschläge ist nicht zu erkennen.
4. **Der Ausschlag bei It. 50 entsteht vor dem Eingriff der Festigkeit**: c bei It. 50 ist eine Auswertung des Entwurfs, den die Aktualisierung der It. 49 (β = 2) geliefert hat; beide Läufe
   stimmen dort auf 1,2e-4 überein, und c(50) stimmt auf 2,3e-4 überein. G = 26,3 ist in der ero-Rechnung eine Folge des Sprungs, nicht seine Ursache.
5. **Der β-Wechsel genügt für den Ausschlag, ohne dass V*_dil nachgeführt wird**: bei It. 25 (V*_dil 0,5299 unverändert) und bei It. 75 (0,5646 unverändert) springt c (×2,26 bzw. ×5,27).
   Bei It. 50 fallen β-Wechsel und Nachführung zusammen (nicht getrennt), bei It. 100 fällt der Wechsel mit einer Nachführung zusammen und es gibt keinen Ausschlag.
6. Rechenaufwand: ohne Festigkeit 22,4 s je Iteration (Median) gegen 26,2 s (−14 %); Schleife 4.387 s gegen 4.987 s (−12 %); CG Zustand 10,5 gegen 11, keine adjungierten CG-Schritte (ero: Median 5).
   Die Festigkeit ero kostet im Vollauf also rund 3,8 s je Iteration (+17 %), gemessen bei vergleichbarer Grundlast (8,84 gegen 8,96 GB); der andere Agent lief nur im aus-Lauf parallel, die Zeit des aus-Laufs ist daher eher zu hoch als zu niedrig.
7. c binär 9,1617 (+4,84 % gegen v0), Brücken 0, Volumina wie im ero-Lauf.

**[A], bleiben stehen (nicht geprüft):**

- **Ursache des Ausschlags am β-Wechsel**: Plausibel ist, dass die Erosion in Variante B bei höherem β feine graue Verbindungen im Entwurf wegnimmt und die Steifigkeit des erodierten Entwurfs einbricht
  (v0 hat keine Erosion und zeigt an den β-Wechseln keinen Anstieg, c fällt dort auf ×0,93 bis ×0,98). Das ist aus den Zahlen nicht belegt; geprüft wurde weder der Einfluss der Erosion noch kleinere β-Stufen.
- **Warum die Fortsetzung ab It. 50 die dünnen Stellen beseitigt, der Vollauf nicht**: der v0-Vorlauf hat bei It. 50 0,716 % / 1.119 dünne Voxel, b1n reduziert sie in 25 Iterationen auf 175; im Vollauf
  sind sie bei It. 49 mit 1.505 höher und gehen kaum zurück. Offene Kandidaten: Schranken-Stauchung des Abgleichs (V*_dil 0,6562 → 0,5557), das Entwurfsstadium bei It. 50 (b1n-entwickelt gegen v0),
  der erste Schritt des Abgleichs mit c = 1954 (G 66) bei β = 4 vom ersten Schritt an, die Auflösung der Prüfgröße. Nichts davon ist getrennt gemessen.
- Die Unterschiede aus gegen ero (+8 % Netz) sind bei einem Lauf je Konfiguration nicht auf Signifikanz geprüft; die Binarisierungsschwelle (0,5000 gegen 0,4831) verändert die Netzprüfung mit,
  der Betrag ist nicht getrennt gemessen.
- Übertragbarkeit auf andere Bauteile; Wirkung bei anderen β-Stufen.

### Antwort auf die Frage

- **Ist die vorübergehende Festigkeitsbindung die Ursache der Abweichung? Nein** (gemessen; Gewissheit hoch für „nicht die Ursache“, mit der Einschränkung eines Laufs je Konfiguration). Netz < 3 mm 1,236 % / 500 Stellen
  ohne Festigkeit gegen 1,143 % / 479 mit ihr; der Entwurf ändert sich um 0,44 % der Elemente (IoU 0,991). Das Verhalten der dünnen Stellen im Vollauf kommt nicht aus der Festigkeitsbedingung.
- **Gibt es Ausschläge bei den β-Wechseln auch ohne Festigkeit? Ja**: c 25,8 (It. 26), 675 (It. 50), 61 (It. 75), der Ausschlag bei It. 50 praktisch gleich groß wie mit Festigkeit. Es ist die Optimierung selbst
  bzw. der β-Wechsel in Variante B, nicht die Bedingung. Die Festigkeitskennzahl G (26,3 und 14,9) war ein Begleitsymptom.

### Was nicht mehr unbesehen gilt

- „Festigkeit am 1-mm-Bauteil … bei 1 mm war sie in den Ausschlägen vorübergehend über 1 … Test: Vollauf ohne Festigkeit“ (Abschnitt „Ursachen der Abweichung im Vollauf“, [A] und Antwort (d) Punkt (i), „die Bindung der Festigkeit“):
  **erledigt**, die Bindung ist nicht die Ursache; von Punkt (i) bleiben nur die großen Ausschläge, und sie bestehen ohne Festigkeit.
- „Ausschlag … als Problem für b1n nur dort, wo die Festigkeitsbedingung bindet“ (Vollauf-Abschnitt, Entscheidungsgrundlage „Ausschlag“): **falsch gewichtet**. Der Ausschlag in c (×60 bei It. 50) besteht ohne Bedingung; die Bedingung
  war nur der Ort, wo er als G > 1 auffiel. Die dort vorgeschlagene Warnung bei einem Sprung von c um mehr als das Fünffache bleibt sinnvoll, hängt aber nicht an der Festigkeit.
- „Dass der β-Wechsel die Ursache ist, folgt hier aus dem zeitlichen Zusammenfallen … Gegenversuch nicht gemacht [A]“ (Vollauf-Abschnitt): für It. 25 und 75 ist die Nachführung von V*_dil als Auslöser ausgeschlossen
  (V*_dil dort unverändert); für It. 50 bleibt es vermischt.
- „Festigkeit ero gewählt (am Bauteil nicht bindend, nicht entscheidbar)“ (Entscheidung des Nutzers): am Bauteil bindet sie auch im Endentwurf ohne Bedingung nirgends (Auslastung ≤ 0,063), ändert den Entwurf um 0,44 %
  der Elemente und kostet im Vollauf +17 % Zeit je Iteration. Die Entscheidung bleibt beim Nutzer; die Zahlen liegen jetzt vor.
- Alle Aussagen, die den Unterschied zwischen Vollauf und Abgleich der Festigkeit zuschrieben, sind erledigt; die Abweichung bleibt ungeklärt.

### Vorschlag für den nächsten Schritt (nichts umgesetzt)

Die Festigkeit entfällt, übrig bleiben die Schranken-Stauchung, das Entwurfsstadium bei It. 50 und die Auflösung. Vorschlag in dieser Reihenfolge: (1) Opus baut die Spike-Option für die Anfangsschranke
(`--schranke-anfang`, `--schranke-halten-bis`, siehe Abschnitt „Ursachen der Abweichung“), dann 1-mm-Vollauf b1n aus mit V*_dil zunächst bei 0,6562 und Stauchung bei It. 60 (rund 75 min); (2) ohne neuen Code ein Vollauf
bei h = 1,5 mm zur Auflösungsfrage (Eignung des Gitters ungeprüft); (3) für die Ausschläge ein Lauf mit feinerer β-Stufung (setzt voraus, dass die Stufung im Spike einstellbar ist; sonst Code).

### Durchsicht

1. **Analyse.** *Gemessen:* alle Zahlen oben (`abgleich.jsonl`, Iteration-für-Iteration-Vergleich, Nachauswertung). Die Hypothese „vorübergehende Festigkeitsbindung stört die Entwicklung“ ist widerlegt,
   die Ausschläge bestehen ohne Festigkeit. *[A], bleiben stehen:* Mechanismus des Ausschlags (Erosion bei höherem β), Ursache der guten Fortsetzung (Schranke, Entwurfsstadium, erster Schritt, Auflösung),
   Signifikanz (ein Lauf), Einfluss der Binarisierungsschwelle auf den Netzvergleich, andere Bauteile. *Gilt nicht mehr unbesehen:* siehe „Was nicht mehr unbesehen gilt“.
2. **Aufräumen.** Spike und Produktcode unverändert. Scratchpad-Skripte (`voll_aus.ps1`, `auswerten_voll_aus.py` als Kopie von `auswerten_voll.py` mit Behandlung von „G leer“, `vergleich_voll_aus.py`,
   `nachauswertung_voll_aus.py`) und die Rohdaten unter `scratchpad\abgleich_voll_aus` gehen verloren, die Zahlen stehen hier. Keine überholten Abschnitte geändert; der alte Abschnitt verweist nicht zurück
   (Rückverweise stehen oben unter „Was nicht mehr unbesehen gilt“).
3. **Optimierung.** Keine (nichts geändert). Gemessen als Nebenbefund: Festigkeit ero +3,8 s je Iteration (22,4 → 26,2 s, Median, Vollauf 1 mm).
4. **Richtigkeit.** Produktcode und Spike unverändert (`git diff --stat -- src spikes` leer); Rückgabewert 0, Wache ohne Abbruch, Rückfälle 0. Zahlen aus den JSONL- und Logdateien; Prozentwerte und Verhältnisse gerechnet.
   `pytest`, `ruff` nicht gelaufen, weil kein Code geändert wurde. Keine Konzeptänderung; die Berichtigung von R_xy = d_min/0,59 steht weiter aus.

## Mindestgröße: Anfangsschranke bei 1 mm und Vollauf bei 1,5 mm (Messung, 04.11.2026)

Anlass: Der 1-mm-Vollauf b1n ab Iteration 0 beseitigt die dünnen Stellen nicht (Netz < 3 mm 1,236 % / 500 Stellen ohne Festigkeit, 1,143 % / 479 mit
`ero`; v0 0,717 % / 365), obwohl die Fortsetzung ab dem v0-Zustand bei Iteration 50 sie beseitigt (Abgleich 0,0605 % / 43). Festigkeit ist als
Ursache ausgeschlossen (Abschnitt „1-mm-Vollauf b1n ohne Festigkeit“). Zwei weitere Kandidaten wurden getrennt gemessen:

- **S2, Schranken-Hypothese [A]:** Der Abgleich setzte V*_dil zunächst auf 0,6562 und stauchte bei Iteration 60 auf 0,5557. Test: Vollauf b1n mit derselben
  Anfangsschranke 0,6562, ohne Nachführung bis Iteration 60, danach Gl. 13. **Das ist eine Näherung** an den Abgleich: der Abgleich startete die Stauchung aus
  dem fertigen v0-Zustand (V_int 0,50, Iteration 50, Fortsetzung); hier entsteht der Zustand vor der Stauchung selbst, übervolumig (V_int 0,62 bis 0,64), und V*_dil landet
  bei 0,5478 statt 0,5557 (siehe unten).
- **S3, Auflösung [A]:** v0 und b1n bei h = 1,5 mm (R_xy = 5,12 mm = 3,4 Voxel; bei 2 mm 2,6 Voxel, bei 1 mm 5,1 Voxel).

Spike `spikes/mindestgroesse_abgleich.py` (Commit 1af5996), **unverändert**; Produktcode und Konzept unverändert. Beispielbauteil `examples\.lauf_claude.yaml`,
Interpreter `so`. Die drei Läufe liefen nacheinander als ein Hintergrundjob (S2 13:01 bis 14:12, S3a bis 14:35, S3b bis 14:55), die Speicherwache (21 GB System) hat nie
ausgelöst (Systemspitze 17,2 GB bei S2, 15,3 GB bei S3a, 17,4 GB bei S3b; Grundlast 8,8 / 9,0 / 13,9 GB, bei S3b lief fremde Last mit), Rückfälle 0, Rückgabewert 0. Alle Zahlen
stammen aus `abgleich.jsonl` je Lauf (Skripte im Scratchpad: `auswerten_voll_aus.py`, `tabelle_s23.py`, `iou_s23.py`, `energie.py`, `eignung_h.py`); nichts geschätzt.

### Aufruf

```powershell
$py = "C:\Users\<user>\miniforge3\envs\so\python.exe"
$sp = "C:\Users\<user>\AppData\Local\Temp\claude\e--Projekte-strukturoptimierer\8bdde739-ceab-430c-aacb-6bfb1d5e01b3\scratchpad"
# S2
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1n --start grund --iterationen 150 --beta-ende 16 --festigkeit aus --zwischen 25 --schlank --gc --schranke-anfang 0.6562 --schranke-halten-bis 60 --ausgabe "$sp\schranke_voll"
# S3a
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.5 --variante v0 --start grund --iterationen 150 --beta-ende 16 --festigkeit mittel --zwischen 25 --schlank --gc --ausgabe "$sp\h15_v0"
# S3b
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.5 --variante b1n --start grund --iterationen 150 --beta-ende 16 --festigkeit aus --zwischen 25 --schlank --gc --ausgabe "$sp\h15_b1n"
```

Standard-R_xy (5,1213 mm), Schwellen 0,75 / 0,5 / 0,25, β-Stufung wie im Produkt. Das Gitter geht bei 1,5 mm formal auf (103 × 19 × 52 Elemente, 81.664 aktive, 1.700 feste,
Lager und Lasten werden gebaut, kein Fehler); ob die **Aufgabe** dabei brauchbar bleibt, zeigt der nächste Unterabschnitt: sie bleibt es nicht.

### S3: Vorbefund, h = 1,5 mm ist für dieses Beispielbauteil kein sauberer Messpunkt

Beide 1,5-mm-Läufe (v0 und b1n) haben **c Kette 2735** (2 mm: rund 8,4; 1 mm: rund 9,2). c springt bei jeder Stufung von p (p 1,5 → 2,0 bei It. 20: 10,3 → 25,3;
p 2,5 bei It. 30: 24,3 → 210,9; p 3,0 bei It. 40: 209,8 → 2737,5), nicht bei β, und bleibt dann bis zum Ende bei 2735. c binär ist 84.928 (beide Läufe).

Untersucht (`energie.py`, `eignung_h.py`; Verschiebung am Endentwurf mit dem Produktoperator gelöst):

| h | Gitter | c des Volldesigns (x = 1 auf allen aktiven Elementen, Kette mit β = 1) | Anteil der größten 50 Elemente an der Energie |
|---|---|---:|---:|
| 2,0 mm | 78 × 15 × 40 | 5,52 | 0,024 |
| 1,75 mm | 89 × 17 × 45 | **3.550** | 0,976 |
| **1,5 mm** | 103 × 19 × 52 | **2.732** | 0,975 |
| 1,6 mm | 97 × 18 × 49 | 5,14 | 0,016 |
| 1,4 mm | 111 × 20 × 56 | 5,40 | 0,013 |

- Beim Endentwurf von S3a sitzen 97,4 % der Energie in den 50 energiereichsten Elementen, alle **aktiv** mit Entwurfsvariable x = 0,93 bis 0,99, aber **Kettenwert ρ = 0,005**.
  Sie liegen bei x ≈ 131 und 139 mm, z ≈ 67 mm (Zeile iz = 45, y über die ganze Breite), in der untersten Zeile über einem Hohlraum und unmittelbar neben Lastknoten der Lastzone (Zylinder r = 7,5 mm um x = 135, z = 60 mm;
  846 Lastknoten mit je 0,118 N). Lastknoten auf der Knotenebene z = 45 haben dort kein Element mit ρ > 0,005 als Nachbarn. Bei 2 mm liegt die größte Energie je Element bei 0,06 % der Summe und dort ist ρ = 1,005 (gemessen).
- Weil auch das **Volldesign** (x = 1) bei 1,5 und 1,75 mm denselben Defekt zeigt, hängt er nicht vom Optimierer ab. Filter und Projektion lassen aus x = 1 wieder 1 werden und die Zonenmaske
  setzt nur leere Elemente auf 0 (diese Elemente sind aktiv); übrig bleibt der Überhangfilter (45°, Brückenlänge 10 mm). **[A], durch Ausschluss geschlossen, nicht direkt gemessen (Kette ohne Überhangfilter nicht gerechnet):**
  Der Überhangfilter setzt die unterste Zeile über dem Hohlraum bei 1,5 und 1,75 mm auf ≈ 0, die Last wird dann über Elemente der Dichte 0,005 (Steifigkeit rund 1e-7) eingeleitet.
- Die Lasteinleitung ist damit **nicht gegen den Überhangfilter geschützt**; bei 1, 1,4, 1,6 und 2 mm bleibt der Fehler aus (Gründe nicht untersucht). Das ist ein Befund über die Aufgabe, kein Befund über b1n.

Folgen für S3: Die Netz- und Voxelmaße der 1,5-mm-Läufe sind Messungen an Entwürfen, deren Nachgiebigkeit zu 97 % von 50 Elementen mit ρ = 0,005 bestimmt wird. Wie stark das den Rest des Entwurfs verformt
(Skalierung von Ziel und Sensitivitäten), ist nicht untersucht. Die Zahlen stehen unten, sind aber **nicht als sauberer Messpunkt für „R in Voxeln“** zu lesen.

### Ergebnis S2: Anfangsschranke 0,6562 mit Stauchung bei It. 60 (1 mm, Vollauf b1n ohne Festigkeit)

Endwerte (Iteration 150) neben den Referenzen:

| | v0 (Abgleich) | b1n Abgleich (ab It. 50) | b1n Vollauf ero | b1n Vollauf aus | **S2: b1n aus, Schranke 0,6562 bis It. 60** |
|---|---:|---:|---:|---:|---:|
| Netz < 3 mm | 0,717 % | 0,0605 % | 1,143 % | 1,236 % | **0,855 %** |
| Stellen | 365 | 43 | 479 | 500 | **452** |
| Brücken | 1 | 0 | 0 | 0 | 0 |
| Voxel ξ < 3 mm | 0,778 % | 0,102 % | 0,712 % | 0,720 % | **0,718 %** |
| Voxel ξ < 2,5 mm | 0,719 % | 0,084 % | 0,547 % | 0,552 % | **0,623 %** |
| dünne Voxel | 1.251 | 202 | 1.133 | 1.117 | **1.122** |
| c Kette | 8,7931 | 9,2688 | 9,1628 | 9,1675 | **9,3547** |
| c binär | 8,7384 | 9,2670 (+6,05 %) | 9,1502 (+4,71 %) | 9,1617 (+4,84 %) | **9,3482 (+6,98 %)** |
| V ξ | 0,49995 | 0,50010 | 0,50040 | 0,50036 | 0,50009 |
| V_dil exakt / ohne Überhangfilter | – | 0,5679 / 0,5677 | 0,5697 / 0,5680 | 0,5696 / 0,5679 | 0,5704 / 0,5695 |
| Grau ξ | 3,65 % | 1,93 % | 2,19 % | 2,17 % | 2,23 % |
| Schwelle (Netz) | 0,4776 | 0,4771 | 0,4831 | 0,5000 | 0,5000 |
| s/It (Median) | 34,0 | 32,3 | 26,2 | 22,4 | 23,1 |
| CG Zustand Median (max) | 19 (27) | 19,5 (53) | 11 (26) | 10,5 (24) | 11 (25) |
| IoU gegen v0 | 1 | 0,829 | 0,699 | 0,698 | 0,728 |
| IoU gegen b1n Abgleich | 0,829 | 1 | 0,732 | 0,731 | 0,776 |
| IoU gegen Vollauf aus | 0,698 | 0,731 | 0,991 (ero) | 1 | 0,810 |

(Spalten v0 bis Vollauf aus aus den vorigen Abschnitten bzw. neu mit `tabelle_s23.py` aus den JSONL ausgelesen; Zeiten der Referenzen mit anderer Grundlast, nur grob vergleichbar. Wandzeit S2 4.194 s,
Schleife 4.019 s, Netzprüfung 157 s, Spitze Kind 6,3 GB.)

- Gegen den Vollauf aus (gleiche Einstellung ohne Schranken-Option): Netz −30,8 % (1,236 → 0,855 %), Stellen −9,6 % (500 → 452); gegen den Vollauf ero −25,2 % / −5,6 %. Gegen v0: +19,2 % / +23,8 %.
  Gegen den Abgleich (0,0605 % / 43): das 14,1-fache / 10,5-fache. Die voxelbasierten Maße ändern sich nicht (ξ < 3 mm 0,720 → 0,718 %, dünne Voxel 1.117 → 1.122; ξ < 2,5 mm 0,552 → 0,623 %).
- c binär +6,98 % gegen v0 (Vollauf aus +4,84 %, Abgleich +6,05 %), Grau ξ 2,23 %. Der Entwurf ist ein anderer (IoU gegen den Vollauf aus 0,810, gegen den Abgleich 0,776).

Zwischenstände (Schwelle 0,5, Voxelöffnung; bis It. 60 liegt V_int bei 0,62 bis 0,64, die Zustände sind nicht mit den Vollläufen vergleichbar):

| It. | c binär | Voxel ξ < 3 mm | dünne Voxel | Grau ξ | V ξ |
|---:|---:|---:|---:|---:|---:|
| 24 | 7,5356 | 0,378 % | 789 | 0,400 | 0,6335 |
| 49 | 7,3146 | 0,419 % | 814 | 0,177 | 0,6235 |
| 74 | 9,3711 | 0,805 % | 1.276 | 0,129 | 0,5053 |
| 99 | 9,3870 | 0,762 % | 1.174 | 0,059 | 0,5000 |
| 124 | 9,3581 | 0,728 % | 1.129 | 0,023 | 0,5002 |
| 150 | 9,3482 | 0,718 % | 1.122 | 0,022 | 0,5001 |

Im Vollauf aus waren es bei It. 74 / 99 / 124 1.424 / 1.288 / 1.199 dünne Voxel; hier 1.276 / 1.174 / 1.129. Der Abgleich erreichte 175 / 239 / 235 (bei It. 74 / 99 / 124).
Die dünnen Voxel steigen von 814 (It. 49, V_int 0,62) auf 1.276 (It. 74, V_int 0,51): die Stauchung beseitigt sie nicht, sie nehmen bei der Rücknahme des Volumens zu (die Zustände haben verschiedenes Volumen, der Vergleich ist nur bedingt).

**Verlauf von c** (Iteration für Iteration, V*_dil bis It. 59 gleich 0,6562):

| It. | Anlass | c | V_int | V_dil (ohne Überhangfilter) | Grau ρ |
|---:|---|---:|---:|---:|---:|
| 24 | | 8,294 | 0,6335 | 0,6541 | 0,400 |
| **25** | β 1 → 2 | 10,303 | 0,6392 | 0,6985 | 0,339 |
| **26** | | **19,002** | 0,5658 | 0,6374 | 0,380 |
| 27 | | 11,577 | 0,5685 | 0,6368 | 0,390 |
| 49 | | 8,444 | 0,6235 | 0,6561 | 0,177 |
| **50** | β 2 → 4 | **24,686** | 0,6245 | 0,6823 | 0,114 |
| 51 | | 19,152 | 0,5930 | 0,6582 | 0,144 |
| 52 | | 11,619 | 0,5816 | 0,6481 | 0,139 |
| 59 | | 9,106 | 0,5985 | 0,6561 | 0,113 |
| **60** | V*_dil 0,6562 → 0,5478 | 9,095 | 0,5988 | 0,6561 | 0,113 |
| 61 | | 11,794 | 0,5693 | 0,6337 | 0,143 |
| 62 | | 24,778 | 0,5282 | 0,6102 | 0,190 |
| **63** | | **531,267** | 0,4603 | 0,5727 | 0,249 |
| 64 | | 195,371 | **0,4213** | 0,5409 | 0,243 |
| 65 | | 72,422 | 0,4463 | 0,5351 | 0,186 |
| 66 | | 21,006 | 0,4595 | 0,5394 | 0,162 |
| 67 | | 16,550 | 0,4701 | 0,5432 | 0,145 |
| 70 | V*_dil → 0,5713 | 13,927 | 0,4783 | 0,5466 | 0,133 |
| 74 | | 12,129 | 0,5053 | 0,5707 | 0,129 |
| **75** | β 4 → 8 | 12,640 | 0,5057 | 0,5796 | 0,061 |
| 99 | | 11,730 | 0,5000 | 0,5728 | 0,059 |
| **100** | β 8 → 16 | 11,348 | 0,4998 | 0,5701 | 0,023 |

- Der Ausschlag liegt **bei der Stauchung** (It. 63, c ×58,3 gegen c der Iteration 59), nicht bei den β-Wechseln: It. 25/26 ×2,29 (19,0), It. 50 ×2,92 (24,7), It. 75 ×1,06, It. 100 ×0,97. c > 20 in It. 50, 62, 63, 64, 65, 66.
  V_int fällt dabei auf 0,4213 (It. 64) unter das Ziel und kehrt bis It. 73 auf 0,50 zurück. Bei den Stufungen von V*_dil danach (It. 70 bis 140) kein Ausschlag (×0,97 bis ×1,01).
- Im Vollauf aus waren die Ausschläge an den β-Wechseln (×2,26 / ×59,7 / ×5,26 / ×0,98) bei It. 50 und 75 groß; **mit der weiten Schranke sind sie dort klein** (×2,92 / ×1,06), dafür kommt der Ausschlag bei der Stauchung. Die Größenordnung des Ausschlags (×58) ist dieselbe wie
  beim β-Wechsel im Vollauf aus (×59,7); der Abgleich hatte c = 1954 im ersten Schritt (V*_dil gestaucht auf 0,5557, β = 4 vom ersten Schritt an).
- V*_dil nach der Stauchung: 0,5478 (Gl. 13 aus V_dil 0,6561 und V_int 0,5988 bei It. 59/60), nicht 0,5557 wie im Abgleich. Die Näherung ist also nicht zielgenau; V*_dil läuft danach bis 0,5695 am Ende und V_dil exakt 0,5704.
- Zeit je Iteration: 23,1 s (Median alle 150), 23,9 s ab It. 50; CG Zustand 11 (max 25); +2,8 % gegen den Vollauf aus (22,4 s; der aus-Lauf lief teils neben einem anderen Agenten).

### Ergebnis S3: 1,5 mm (v0 und b1n), siehe den Vorbefund oben

Endwerte (Iteration 150) neben den 2-mm- und 1-mm-Referenzen:

| | 2 mm v0 aus | 2 mm b1n aus | 1,5 mm v0 (mittel) | **1,5 mm b1n (aus)** | 1 mm v0 | 1 mm b1n Vollauf aus |
|---|---:|---:|---:|---:|---:|---:|
| R_xy in Voxeln | 2,6 | 2,6 | 3,4 | 3,4 | 5,1 | 5,1 |
| Netz < 3 mm | 1,020 % | 0,179 % | 1,0197 % | **2,3453 %** | 0,717 % | 1,236 % |
| Stellen | 293 | 136 | 461 | **602** | 365 | 500 |
| Brücken | 2 | 0 | 1 | 0 | 1 | 0 |
| Voxel ξ < 3 mm | 1,223 % | 0,653 % | 0,712 % | **0,203 %** | 0,778 % | 0,720 % |
| Voxel ξ < 2,5 mm | 1,166 % | 0,501 % | 0,712 % | 0,203 % | 0,719 % | 0,552 % |
| dünne Voxel | 237 | 169 | 348 | **142** | 1.251 | 1.117 |
| c Kette | 8,3934 | 8,8976 | 2735,29 | 2735,37 | – | 9,1675 |
| c binär | 8,4592 | 8,5680 | 84.928,45 | 84.928,77 | 8,7384 | 9,1617 |
| Grau ξ | 1,08 % | 4,80 % | 2,52 % | 1,93 % | 3,65 % | 2,17 % |
| Schwelle (Netz) | – | – | 0,4847 | 0,4868 | 0,4776 | 0,5000 |
| V_dil exakt / ohne | – | – | – | 0,5829 / 0,5810 | – | 0,5696 / 0,5679 |
| s/It (Median) | 1,87 | 2,06 | 7,12 | 5,84 | 34,0 | 22,4 |
| CG Zustand Median (max) | 7 (11) | 8 (15) | 14 (27) | 13 (24) | 19 (27) | 10,5 (24) |
| Netz-Änderung b1n gegen v0 | | −82,5 % / −53,6 % Stellen | | **+130 % / +30,6 % Stellen** | | +72 % / +37 % Stellen |
| Voxel ξ < 3 mm b1n gegen v0 | | −46,6 % | | **−71,5 %** | | −7,5 % |
| dünne Voxel b1n gegen v0 | | −28,7 % | | **−59,2 %** | | −10,7 % |

(2-mm-Werte aus dem Abschnitt „Ursachen der Abweichung im Vollauf“, L1b und L3; 1-mm-Werte aus den vorigen Abschnitten. Zeiten verschiedener Rechnerlast; 1,5 mm: Wandzeit v0 1.420 s,
b1n 1.157 s; Spitze Kind je 2,27 GB; v0 mit Festigkeit `mittel` gerechnet, b1n ohne, die 1,28 s Unterschied je Iteration sind teils die Festigkeit. **Während S3b lief ich leichte Auswertungen und Einzellösungen
(Energie, Lastknoten, Eignungsprüfung) auf demselben Rechner; die Zeit von S3b (und die Grundlast 13,9 GB) ist davon nicht frei.**)

- **Die beiden Maße widersprechen sich bei 1,5 mm**: nach dem Netzmaß ist b1n **schlechter** als v0 (+130 % Fläche, +31 % Stellen, Brücken 0 gegen 1), nach den Voxelmaßen **besser** (ξ < 3 mm −71,5 %, dünne Voxel −59,2 %).
  Bei 2 mm gehen beide in dieselbe Richtung (−82,5 % / −46,6 %), bei 1 mm Vollauf ebenfalls schwach gegensätzlich (Netz +72 %, Voxel −7,5 %).
- Die Voxelmaße unterscheiden sich bei 1,5 mm kaum zwischen < 3 und < 2,5 mm (0,203 % beide, v0 0,712 % beide): bei h = 1,5 mm gibt es Wände von 1,5 und 3,0 mm, aber keine dazwischen; die Grenze 3,0 mm fällt
  mit der Dicke einer **Zwei-Voxel-Wand** (2 × 1,5 mm) zusammen. Das Netzmaß (geglättete Fläche, Schwelle 0,4868) kann eine solche Wand knapp unter 3 mm erfassen. Das ist **[A]**, nicht getrennt gemessen
  (Netz mit anderer Grenze, z. B. 2,9 mm, nicht erzeugt); es würde die +130 % ohne Widerspruch zu den Voxelmaßen erklären.
- Verlauf von c: ohne Aussagekraft für die β-Wechsel (c ist bei beiden Läufen ab It. 40 ≈ 2737, Änderungen ×1,00); die Sprünge laufen mit p (siehe Vorbefund).
  Dünne Voxel bei b1n gehen von 505 (It. 24) auf 142 zurück, bei v0 von 270 (It. 24) auf 362 (It. 124) und 348 (It. 150).
- IoU der Endentwürfe v0 gegen b1n bei 1,5 mm: 0,777 (12,5 % der aktiven Elemente verschieden).

### Befund

**Gemessen** (je ein Lauf, deterministisch):

1. **S2: Die weite Anfangsschranke mit Stauchung bei It. 60 beseitigt die dünnen Stellen im Vollauf nicht.** Netz < 3 mm 0,855 % / 452 Stellen gegen 1,236 % / 500 im Vollauf ohne Schranken-Option
   (−31 % Fläche, −10 % Stellen) und gegen 0,0605 % / 43 im Abgleich (14-faches bzw. 10,5-faches). Die Voxelmaße (ξ < 3 mm 0,718 %, dünne Voxel 1.122) sind unverändert gegenüber dem Vollauf aus (0,720 %, 1.117).
   Die Hypothese „die Stauchung der Schranke ist der Mechanismus“ ist **in dieser Form (weite Anfangsschranke 0,6562, Näherung, ohne den fertigen v0-Zustand) nicht bestätigt**.
2. **Die Stauchung erzeugt einen eigenen Ausschlag** (c 531, ×58 bei It. 63; V_int bis 0,4213), und die dünnen Voxel steigen dabei von 814 auf 1.276. Dagegen sind die Ausschläge an den β-Wechseln It. 50 (×2,9) und 75 (×1,06) bei der weiten
   Schranke klein, während sie im Vollauf aus ×59,7 und ×5,3 waren. Gemessen ist der Zusammenhang der Größe des Ausschlags mit dem Abstand zwischen V_dil und V*_dil; **[A]:** dass der Ausschlag dort entsteht, wo V_dil auf V*_dil zurückgeführt wird (β-Wechsel bei enger Schranke, Stauchung bei weiter), ist eine Deutung.
3. **c binär** wird gegenüber dem Vollauf aus schlechter (+6,98 % statt +4,84 % gegen v0) und liegt in der Nähe des Abgleichs (+6,05 %), obwohl die dünnen Stellen nicht beseitigt sind: der c-Zuwachs des Abgleichs ist also nicht an die Beseitigung der dünnen Stellen gebunden (Deutung offen).
4. **S3: h = 1,5 mm macht die Aufgabe für dieses Bauteil degeneriert** (c Kette 2735 statt rund 9; auch c des Volldesigns 2.732, bei 1,75 mm 3.550, bei 1,4 und 1,6 mm 5,4 und 5,1, bei 2 mm 5,5): 97,5 % der Energie in 50
   Elementen mit x ≈ 0,95 und ρ = 0,005 in der untersten Zeile über einem Hohlraum neben den Lastknoten. Ursache nach Ausschluss der übrigen Stufen der Überhangfilter (nicht direkt gemessen, siehe [A]).
5. **Auf dieser Grundlage (nicht sauber)**: b1n gegen v0 bei 1,5 mm: Netz +130 % / Stellen +31 %, aber ξ < 3 mm −71,5 %, dünne Voxel −59,2 %. Die Wirkung von b1n auf das Netzmaß ist bei 1,5 mm **nicht** die von 2 mm (−82,5 %); sie ist
   auch nicht die schwache Wirkung des 1-mm-Vollaufs (+72 %): sie ist schlechter als beide. Nach dem Voxelmaß ξ < 3 mm ist die Wirkung bei 1,5 mm (−71,5 %) stärker als bei 2 mm (−46,6 %) und bei 1 mm (−7,5 %). Das Voxelmaß liefert also keinen monotonen Gang mit h.
6. Rechenaufwand, Speicher: S2 23,1 s je Iteration (1 mm, 270.525 aktive Elemente), 1,5 mm 5,8 bis 7,1 s je Iteration (81.664 aktive Elemente); Spitze Kind 6,3 GB (S2), 2,3 GB (1,5 mm).

**[A], bleiben stehen (nicht geprüft):**

- **Mechanismus der guten Fortsetzung.** Übrig bleiben: das Entwurfsstadium bei It. 50 (der v0-Zustand hat bei It. 50 0,716 % und 1.119 dünne Voxel, b1n reduziert sie in 25 Iterationen auf 175; ein b1n-Zustand bei It. 49 hat
  1.505 und kommt nicht mehr zurück), der erste Schritt der Fortsetzung mit c = 1954 bei β = 4, und die Frage, ob b1n überhaupt dünne Stellen **beseitigt**, die schon als gerundete, binäre Wände angelegt sind (Fortsetzung), aber nicht verhindert, dass sie in einer
  grauen Entwurfsphase **entstehen** (Vollauf). Dazu passt: Die dünnen Voxel entstehen im Vollauf bei der Verfestigung (It. 24 bis 49: 3.164 → 1.505), nicht erst am Ende. Getrennt gemessen ist nichts davon. **Hybridlauf** ist der gezielte Test (unten).
- **Netzmaß bei 1,5 mm** (Zwei-Voxel-Wand = 3,0 mm = Grenze), nicht getrennt.
- **Überhangfilter als Ursache der Degeneration bei 1,5 und 1,75 mm** (nur durch Ausschluss), und ob dieselbe Unstetigkeit bei anderen Auswahlradien oder Bauteilen auftritt.
- **Abhängigkeit der Wirkung von R in Voxeln**: durch die Degeneration bei 1,5 mm nicht trennbar. Bei 2 mm (2,6 Voxel) wirkt b1n von Iteration 0 an, bei 1 mm (5,1 Voxel) nicht. Ob das an R/h, an der Voxelzahl (270k gegen 32k aktive Elemente)
  oder am Netzmaß liegt (bei 1 mm zählen auch Zwei-Voxel-Wände von 2 mm und Drei-Voxel-Wände von 3 mm), wird durch diese Läufe **nicht getrennt**.
- Signifikanz (ein Lauf je Konfiguration), andere Bauteile, andere Schwellen und β-Stufen.

### Antworten

- **(S2) Beseitigt die weite Anfangsschranke mit Stauchung bei It. 60 im Vollauf die dünnen Stellen? Nein.** Netz < 3 mm 0,855 % / 452 Stellen (gegen 1,236 % / 500 ohne die Option, gegen 0,0605 % / 43 im Abgleich),
  Voxelmaße unverändert. Die Hypothese ist in dieser Form widerlegt; als Näherung (übervolumiger Zustand vor der Stauchung, V*_dil 0,5478 statt 0,5557) bleibt sie für den exakten Abgleich zu beachten.
  Gewissheit: hoch für „diese Näherung ändert den Vollauf kaum“, mittel für „die Stauchung ist generell nicht der Mechanismus“ (ein Lauf, Näherung nicht zielgenau).
- **(S3) Wo geht die Wirkung von b1n verloren?** Mit diesen Läufen **nicht entscheidbar**: die Aufgabe ist bei h = 1,5 mm degeneriert (Bolzenlast gegen Überhangfilter), die Netzzahlen sind keine saubere Messung (b1n +130 % gegen v0, Voxelmaße −71,5 %).
  Der Trend 2 mm (stark) → 1 mm (Vollauf: schwach) ist durch 1,5 mm nicht gestützt und nicht widerlegt. Ob die Wirkung eine Funktion von R/h, der Voxelzahl oder der Messgröße ist, lässt sich aus diesen Läufen nicht ablesen.
  Gewissheit: hoch für „1,5 mm ist hier kein sauberer Messpunkt“, keine für die Frage nach R/h.

### Was nicht mehr unbesehen gilt

- „Schranken-Stauchung des Abgleichs (V*_dil 0,6562 → 0,5557) als Kandidat für die Ursache der guten Fortsetzung“ (Abschnitt „1-mm-Vollauf b1n ohne Festigkeit“, [A]; Abschnitt „Ursachen der Abweichung“): in der Näherung
  **nicht bestätigt**; die Stauchung erzeugt dünne Stellen eher, als dass sie sie beseitigt. Offen bleibt der Unterschied des Ausgangszustands (v0-Zustand bei It. 50 gegen übervolumiger Zustand).
- „Ein Vollauf bei h = 1,5 mm würde die Auflösungsfrage zwischen 2 und 1 mm stützen; ob das Beispielgitter bei 1,5 mm sauber aufgeht, ist nicht geprüft“ (Abschnitt „Ursachen der Abweichung“, Vorschlag 3): **geprüft, das Gitter geht formal auf, die Aufgabe nicht.**
  Neue Prüfung vor jedem Lauf bei neuer Voxelkante: c des Volldesigns (x = 1) lösen und die Energie der größten 50 Elemente ansehen (`eignung_h.py`, rund 1 min je h).
- Alle Aussagen, dass die Beispielaufgabe für beliebige h denselben Lastpfad hat, sind für h = 1,5 und 1,75 mm falsch (c des Volldesigns 2.732 / 3.550 statt rund 5,5); die Bolzenlast ist nicht gegen den Überhangfilter geschützt [A, Ursache durch Ausschluss].
  Das gehört gegebenenfalls ins Produkt (Warnung bei einem Verhältnis c Volldesign zu c bei grobem h oder Prüfung „Lastknoten ohne tragendes Element“), Entscheidung beim Nutzer.
- Die Deutung der Ausschläge an den β-Wechseln als Eigenschaft von b1n allein (Abschnitt „1-mm-Vollauf b1n ohne Festigkeit“): mit der weiten Schranke bleiben sie bei It. 50 und 75 klein (×2,9 / ×1,06); der Ausschlag hängt am Abstand von V_dil zu V*_dil.
  Der Ausschlag der Stauchung (×58) ist von derselben Größe wie der des β-Wechsels bei enger Schranke (×60). Mechanismus nach wie vor [A].

### Vorschlag für den nächsten Schritt (nichts umgesetzt)

1. **Hybridläufe, ohne neuen Code:** v0 bis Iteration x, dann b1n fortsetzen; x = 50 war der Abgleich selbst (0,0605 % / 43), x = 0 ist der Vollauf (1,236 % / 500). Gesucht ist der Wechselzeitpunkt, ab dem b1n die dünnen Stellen
   nicht mehr beseitigt, z. B. x = 25 und x = 10 (je ein v0-Vorlauf `--iterationen x` mit `--festigkeit mittel`, der den Checkpoint am Ende schreibt, dann `--start <Checkpoint> --iterationen 150 --variante b1n`; die Checkpoint-Datei wird
   je Lauf überschrieben, der vorhandene Vorlauf liegt nur bei It. 50). Kosten je Hybrid rund 15 min Vorlauf plus 45 bis 55 min Fortsetzung. Das trennt „Entwurfsreife bei der Umschaltung“ von „Schranke“ und „Auflösung“.
2. Für die Auflösungsfrage statt 1,5 mm **1,6 mm** (R = 3,2 Voxel, 67.787 aktive Elemente) und **1,4 mm** (3,66 Voxel, 100.080): c des Volldesigns 5,14 und 5,40, also unauffällig (Prüfung `eignung_h.py`); je v0 und b1n rund 25 min, zusammen etwa 100 min.
   Dazu das Netzmaß zusätzlich bei 2,9 mm (zur Prüfung der Zwei-Voxel-Wand-Vermutung).
3. Die Lasteinleitung gegen den Überhangfilter prüfen (Direktmessung: Kette ohne Überhangfilter bei 1,5 mm, ein Lösungsschritt), danach der Entscheidung des Nutzers vorlegen, ob die Lastzone geschützt wird;
   ein Test, der c des Volldesigns über mehrere h prüft, gehört dann in die Tests.

### Durchsicht

1. **Analyse.** *Gemessen:* alle Zahlen oben (drei Läufe, `abgleich.jsonl`, IoU aus `x_ende.npy`, Eignungsprüfung über fünf Voxelkanten). Die Schranken-Hypothese ist in der Näherung nicht bestätigt, h = 1,5 mm ist für dieses Bauteil
   ein degenerierter Messpunkt. *[A], bleiben stehen:* Überhangfilter als Ursache der Degeneration, Mechanismus der Fortsetzung (Entwurfsstadium oder Beseitigung gegen Entstehung), Netzmaß bei Zwei-Voxel-Wänden, R/h gegen Voxelzahl gegen Messgröße, Signifikanz.
   *Gilt nicht mehr unbesehen:* siehe „Was nicht mehr unbesehen gilt“.
2. **Aufräumen.** Spike und Produktcode unverändert (`git diff --stat -- src spikes` leer). Scratchpad-Skripte (`s23.ps1`, `tabelle_s23.py`, `iou_s23.py`, `energie.py`, `eignung_h.py`, `konnex.py`, `lastknoten.py`, `lagerknoten.py`, `gitter_15.py`) und
   Rohdaten unter `scratchpad\schranke_voll`, `h15_v0`, `h15_b1n` gehen verloren, die Zahlen stehen hier. Keine überholten Abschnitte geändert.
3. **Optimierung.** Keine (nichts geändert; Laufzeiten stehen oben).
4. **Richtigkeit.** Alle drei Läufe Rückgabewert 0, Wache ohne Abbruch, Rückfälle 0. Zahlen aus den JSONL- und Skriptausgaben; Prozentwerte und Verhältnisse gerechnet (Referenz v0 bzw. Vollauf aus). `pytest`, `ruff` nicht gelaufen, weil kein Code
   geändert wurde. Keine Konzeptänderung; die Berichtigung von R_xy = d_min/0,59 steht weiter aus.

## Mindestgröße: Hybridläufe v0 dann b1n bei 1 mm (Messung, 04.11.2026)

Anlass: b1n von Iteration 0 an (Vollauf) beseitigt die dünnen Stellen bei 1 mm nicht (Netz < 3 mm 1,236 % / 500 Stellen ohne Festigkeit; v0 0,717 % / 365), die Fortsetzung ab dem
v0-Zustand bei Iteration 50 (Abgleich, faktisch ein Hybrid: v0 bis 50, dann b1n) dagegen schon (0,0605 % / 43). Die Abschnitte „Anfangsschranke bei 1 mm und Vollauf bei 1,5 mm“ und
„1-mm-Vollauf b1n ohne Festigkeit“ schlossen Festigkeit, Schranken-Stauchung (in der Näherung) und h = 1,5 mm (degeneriert) als Erklärung aus; übrig blieb das Entwurfsstadium bei der
Umschaltung. Frage: **Ab welcher Entwurfsreife wirkt b1n noch?** Test **[A]:** Umschaltpunkte x = 10 und x = 25 (x = 0 Vollauf und x = 50 Abgleich liegen vor); Entscheidungsregel vorab: wirkt
b1n bei x = 10 und 25 wie bei 50 (Netz unter 0,2 %), ist die Wirkung keine Funktion der Reife; wirkt es erst ab x = 50, gibt es einen Schwellwert zwischen 25 und 50; dazwischen eine Funktion von x.

Spike `spikes/mindestgroesse_abgleich.py` (Commit 1af5996), **unverändert**; Produktcode und Konzept unverändert. Beispielbauteil `examples\.lauf_claude.yaml`, 1 mm, 270.525 aktive
Elemente, Interpreter `so`. Vier Läufe nacheinander als Hintergrundjobs (15:39 bis 18:35, Wandzeit zusammen 10.522 s = 2,92 h), kein fremder Rechenlauf außer einem leerlaufenden Webserver (Python, 4 MB);
die Speicherwache (21 GB System) hat nie ausgelöst, alle vier Rückgabewerte 0, Rückfälle 0. Alle Zahlen stammen aus `abgleich.jsonl` je Lauf (Scratchpad-Skripte `hybrid_auswerten.py`,
`hybrid_detail.py`, `hybrid_vorlauf_vgl.py`, `hybrid_iou.py`, `zwischen_zeigen.py`); nichts geschätzt.

### Aufruf

```powershell
$py = "C:\Users\<user>\miniforge3\envs\so\python.exe"
$sp = "C:\Users\<user>\AppData\Local\Temp\claude\e--Projekte-strukturoptimierer\8bdde739-ceab-430c-aacb-6bfb1d5e01b3\scratchpad"
# v0-Vorlauf bis Iteration x (x = 10, 25), schreibt am Ende den Checkpoint
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante v0 --start grund --iterationen 10 --beta-ende 16 --festigkeit mittel --zwischen 0 --ohne-netz --schlank --gc --ausgabe "$sp\hybrid_v10"
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante v0 --start grund --iterationen 25 --beta-ende 16 --festigkeit mittel --zwischen 0 --ohne-netz --schlank --gc --ausgabe "$sp\hybrid_v25"
# b1n-Fortsetzung bis Iteration 150, ohne Festigkeit
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1n --start "$sp\hybrid_v10\checkpoint.npz" --iterationen 140 --beta-ende 16 --festigkeit aus --zwischen 25 --schlank --gc --ausgabe "$sp\hybrid_b10"
& $py -u spikes\mindestgroesse_abgleich.py lauf --h 1.0 --variante b1n --start "$sp\hybrid_v25\checkpoint.npz" --iterationen 125 --beta-ende 16 --festigkeit aus --zwischen 25 --schlank --gc --ausgabe "$sp\hybrid_b25"
```

Die Zählung im Spike läuft über den Checkpoint weiter (H10: Iterationen 10 bis 149, H25: 25 bis 149, Ende bei 150; p und β folgen der absoluten Iteration). `--zwischen 25` zählt **ab dem Start der Fortsetzung**:
Zwischenstände H10 bei It. 34, 59, 84, 109, 134, H25 bei 49, 74, 99, 124, Abgleich bei 74, 99, 124 (also nach je 25 b1n-Iterationen, nicht an denselben absoluten Iterationen). Die Nachführung von V*_dil im Takt 10
läuft ebenfalls ab dem Start (H10: 20, 30, …; H25: 35, 45, …; Abgleich: 60, 70, …).

**Vorlauf-Kontrolle.** Beide Vorläufe liefern c, V und Grau der Iterationen 0 bis x **bitgleich** (relative Abweichung 0,0) gegen den vorhandenen Vorlauf bis 50
(`scratchpad\abgleich_1mm\vorlauf\abgleich.jsonl`), ebenso p und β: derselbe Weg, Checkpoint am Ende der Iteration x.

**Vergleichbarkeit (Unterschiede, die bleiben).** (1) Der Abgleich (x = 50) lief mit `--festigkeit ero`, die neuen Fortsetzungen und der Vollauf (x = 0) mit `aus`; bei 1 mm war der Unterschied ero/aus im
Vollauf +8 % in der Netzfläche (1,143 % gegen 1,236 %) bei IoU 0,991. (2) Die Binarisierungsschwelle der Netzerzeugung ist bei x = 0 und x = 10 0,5000, bei x = 25 und x = 50 0,4768 und 0,4771 (Bisektion);
das ändert Netz- und Voxelmaß mit, der Betrag ist nicht getrennt gemessen. (3) Ein Lauf je Konfiguration, keine Streuung. (4) Die Anfangsschranke V*_dil (Gl. 13 aus dem Zustand bei der Umschaltung) ist **nicht**
bei allen gleich (siehe unten): sie hängt vom Zustand ab und ist damit Teil dessen, was „x“ hier ändert.

### Ergebnis: Endwerte (Iteration 150, mittlerer Entwurf, β = 16)

| | v0 (Abgleich) | x = 0 (Vollauf aus) | **x = 10** | **x = 25** | x = 50 (Abgleich, ero) |
|---|---:|---:|---:|---:|---:|
| Netz < 3 mm | 0,717 % | 1,236 % | **1,117 %** | **0,517 %** | 0,0605 % |
| Stellen | 365 | 500 | **396** | **358** | 43 |
| Brücken | 1 | 0 | 0 | 0 | 0 |
| Voxel ξ < 3 mm | 0,778 % | 0,720 % | **0,541 %** | **0,357 %** | 0,102 % |
| Voxel ξ < 2,5 mm | 0,719 % | 0,552 % | 0,452 % | 0,281 % | 0,084 % |
| dünne Voxel | 1.251 | 1.117 | **869** | **631** | 202 |
| c Kette | 8,7931 | 9,1675 | 8,8507 | 9,5362 | 9,2688 |
| c binär (gegen v0) | 8,7384 | 9,1617 (+4,84 %) | **8,8361 (+1,12 %)** | **9,5342 (+9,11 %)** | 9,2670 (+6,05 %) |
| V ξ | 0,49995 | 0,50036 | 0,50024 | 0,50004 | 0,50010 |
| V_dil exakt / ohne Überhangfilter | – | 0,5696 / 0,5679 | 0,5759 / 0,5739 | 0,5637 / 0,5633 | 0,5679 / 0,5677 |
| Abweichung ohne gegen exakt | – | −0,30 % | −0,35 % | −0,08 % | −0,03 % |
| Grau ξ | 3,65 % | 2,17 % | 2,44 % | 1,89 % | 1,93 % |
| Schwelle (Netz) | 0,4776 | 0,5000 | 0,5000 | 0,4768 | 0,4771 |
| IoU gegen v0 | 1 | 0,698 | 0,700 | 0,734 | 0,829 |
| IoU gegen x = 0 | 0,698 | 1 | 0,855 | 0,738 | 0,731 |
| IoU gegen x = 25 | 0,734 | 0,738 | 0,678 | 1 | 0,809 |
| IoU gegen x = 50 | 0,829 | 0,731 | 0,700 | 0,809 | 1 |

Relativ zu v0: Netzfläche x = 0 +72 %, x = 10 +56 %, x = 25 −28 %, x = 50 −92 %; Stellen +37 %, +8,5 %, −1,9 %, −88 %; Voxel ξ < 3 mm −7,5 %, −30,5 %, −54,1 %, −86,9 %; dünne Voxel −10,7 %, −30,5 %,
−49,6 %, −83,9 %. Die voxelbasierten Maße ändern sich über x = 0, 10, 25, 50 **monoton**; das Netzmaß ebenfalls (Fläche 1,236 → 1,117 → 0,517 → 0,0605 %), bei den Stellen ist der Gang flacher (500 → 396 → 358 → 43).

**Entwurf zum Zeitpunkt der Umschaltung (v0-Vorlauf, mittlerer Entwurf, Schwelle 0,5; Endbewertung der Vorläufe):**

| | x = 10 | x = 25 | x = 50 |
|---|---:|---:|---:|
| Grau ξ | 74,8 % | 59,2 % | 28,2 % |
| p / β der Fortsetzung | 1,5 / 1 | 2,0 / 2 | 3,0 / 4 |
| dünne Voxel | **255** | **653** | **1.119** |
| Voxel ξ < 3 mm | 0,191 % | 0,421 % | 0,716 % |
| V ξ | 0,4994 | 0,4987 | 0,4990 |
| V_int / V_dil ohne bei der ersten Iteration | 0,4994 / 0,5489 | 0,4847 / 0,6341 | 0,4794 / 0,6291 |
| Anfangsschranke V*_dil (Gl. 13) | 0,5496 | 0,6541 | 0,6562 |
| c erste Iteration (b1n) gegen c der letzten v0-Iteration | 11,70 gegen 8,20 (×1,4) | 49,05 gegen 11,36 (×4,3) | 1.954 gegen 10,64 (×184) |
| CG Zustand erste Iteration | 9 | 18 | 40 |

(Die Endbewertung der Vorläufe kostete bei x = 10 1.693 s: der Löser für `c binär` scheiterte nach 2.000 Iterationen an freien Inseln im binarisierten Frühzustand, `c binär` ist dort leer; bei x = 25 87 s, `c binär` 16.320
und damit ohne Aussage. Die Zahl der dünnen Voxel stammt nicht aus der FE-Lösung und ist gültig.)

### Verlauf der dünnen Voxel (Voxelöffnung 3 mm, Schwelle 0,5, ohne Netz; `Zwischenstände`)

Absolute Iteration, nach b1n-Iterationen (+n) seit der Umschaltung:

| Lauf | Umschaltung | +24/25 | +49/50 | +74/75 | +99/100 | +124/125 | Ende (150) |
|---|---:|---:|---:|---:|---:|---:|---:|
| x = 0 (It. 24 / 49 / 74 / 99 / 124) | – | **3.164** | 1.505 | 1.424 | 1.288 | 1.199 | 1.117 |
| x = 10 (It. 34 / 59 / 84 / 109 / 134) | 255 | **1.481** | **1.595** | 1.128 | 934 | 886 | 869 |
| x = 25 (It. 49 / 74 / 99 / 124) | 653 | **1.213** | 848 | 830 | 713 | – | 631 |
| x = 50 (It. 74 / 99 / 124) | 1.119 | **175** | 239 | 235 | – | – | 202 |
| v0 (It. 74 / 99 / 124 / 150) | 1.119 | 1.012 | 1.109 | 1.265 | – | – | 1.251 |

(Spaltenüberschrift „+24/25“ = die Zwischenstände nach 25 Iterationen der Fortsetzung; die absolute Iteration steht in der Zeilenbeschriftung. Bei x = 0 ist die Spalte der Stand bei It. 24, kein Umschaltzeitpunkt.)

Voxel ξ < 3 mm (%) an denselben Stellen: x = 10: 0,918 / 1,054 / 0,726 / 0,596 / 0,557 / Ende 0,541; x = 25: 0,743 / 0,518 / 0,496 / 0,415 / Ende 0,357; x = 50: 0,088 / 0,122 / 0,119 / Ende 0,102.
`c binär` der Zwischenstände (Schwelle 0,5): x = 10: 8,5619 / 8,7707 / 8,8045 / 8,8397 / 8,8318; x = 25: 9,3030 / 9,5498 / 9,5685 / 9,5416; x = 50: 9,1631 / 9,2694 / 9,2686.

### Ausschläge von c (Iteration für Iteration; b1n-c ist c am erodierten Entwurf, nicht gleich dem v0-c)

| Anlass | x = 0 | x = 10 | x = 25 | x = 50 (Abgleich) |
|---|---|---|---|---|
| Umschaltung (erste b1n-Iteration) | – | 11,70 (×1,4 gegen v0-c) | **49,05** (×4,3) | **1.954** (×184, G 65,9) |
| Stauchung von V*_dil (erste Nachführung) | Nachführungen ohne Ausschlag | It. 20: V* 0,5496 → 0,5298, kein Ausschlag | It. 35: V* 0,6541 → 0,5432; c 10,06 → 31,13 bei It. 37 (×3,1), V_int bis 0,4417 | It. 60: V* 0,6562 → 0,5557; c 9,63 → 183,9 bei It. 63 (×19), V_int bis 0,4469 |
| β 1 → 2 (It. 25) | c 25,80 bei It. 26 (×2,26) | 24,85 bei It. 26 (×2,13) | (fällt mit der Umschaltung zusammen) | – |
| β 2 → 4 (It. 50) | **674,96** (×59,7) | **423,10** (×37,8) | **75,65** (×6,4) | (fällt mit der Umschaltung zusammen) |
| β 4 → 8 (It. 75) | 61,01 (×5,3) | 15,07 (×1,31) | 12,98 (×1,10) | 11,75 (×1,01) |
| β 8 → 16 (It. 100) | 11,16 (×0,98) | 10,79 (×0,97) | 11,42 (×0,99) | 11,01 (×0,97) |
| größtes c / Iterationen mit c > 20 | 674,96 bei It. 50; It. 26, 50, 51, 75 | 423,10 bei It. 50; It. 26, 50 | 75,65 bei It. 50; It. 25, 37, 38, 50 | 1.954 bei It. 50; It. 50, 51, 63, 64 |

Größter Abstand V_dil (ohne Überhangfilter) − V*_dil: x = 10 +0,0447 (It. 25, β-Wechsel), x = 25 +0,1074 (It. 35, Stauchung), x = 50 +0,0996 (It. 60, Stauchung), x = 0 +0,0436 (It. 25).
V_int sinkt in den Ausschlägen bis 0,4242 (x = 10, It. 26), 0,4417 (x = 25, It. 37), 0,4469 (x = 50, It. 63), 0,4184 (x = 0, It. 26).

### Rechenaufwand

| | x = 0 | x = 10 | x = 25 | x = 50 (ero) |
|---|---:|---:|---:|---:|
| s/It (Median, alle Iterationen der Fortsetzung) | 22,4 | 22,1 | 26,3 | 32,3 |
| s/It (Median, It. 100–149) | 21,1 | 21,2 | 24,4 | 29,5 |
| CG Zustand Median (max) | 10,5 (24) | 10,0 (25) | 16,0 (50) | 19,5 (53) |
| CG adjungiert Median (max) | 0 | 0 | 0 | 8 (42), wegen ero |
| Rückfälle | 0 | 0 | 0 | 0 |
| Schleife `lauf_s` | 4.387 s | 3.614 s (140 It.) | 3.852 s (125 It.) | 3.861 s (100 It.) |
| Wandzeit | 4.564 s | 3.783 s | 4.070 s | 4.015 s |
| Netzprüfung | 159 s | 151 s | 197 s | 136 s |
| Spitze Kind | 7,98 GB | 6,33 GB | 6,31 GB | 6,40 GB |
| System max | 13,88 GB | 14,75 GB | 17,32 GB | 13,34 GB |

Vorläufe: V10 Wand 1.950 s (Schleife 240 s, Endbewertung 1.693 s, Spitze Kind 8,01 GB, System max 18,41 GB), V25 Wand 719 s (Schleife 613 s, Bewertung 87 s, Spitze 6,35 GB, System max 17,82 GB).
Die Läufe x = 0 und x = 10 sind je Iteration gleich schnell (22 s), x = 25 ist 19 % langsamer, hat aber auch das größere CG (16 gegen 10); die Systemlast war dort höher (17,3 gegen 14,8 GB), ob davon Rechenlast
anderer Programme kam, ist nicht erfasst. Wo der Zeitunterschied herkommt, ist deshalb **nicht getrennt**.

### Befund

**Gemessen** (je ein Lauf, deterministisch; die Vorläufe bitgleich zum vorhandenen Vorlauf):

1. **Die Wirkung von b1n auf die dünnen Stellen ist eine monotone Funktion des Umschaltpunkts x, aber nicht linear.** Netzfläche < 3 mm: 1,236 % (x = 0), 1,117 % (10), 0,517 % (25), 0,0605 % (50); dünne Voxel 1.117, 869, 631, 202;
   Voxel ξ < 3 mm 0,720, 0,541, 0,357, 0,102 %. Gegen v0 (0,717 %): bei x = 10 und 0 **schlechter**, bei x = 25 um 28 % **besser**, bei x = 50 um 92 % besser. Die vorab festgelegte Regel („wirkt bei 10 und 25 wie bei 50“) ist **nicht erfüllt**:
   die Wirkung ist keine Wirkung „ab irgendeiner Reife“, sondern wächst mit x. Die Schritte sind uneinheitlich: Netzfläche 0 → 10 −0,12, 10 → 25 −0,60, 25 → 50 −0,46 Prozentpunkte (größter Schritt 10 → 25); Stellen 500 → 396 → 358 → 43 (−104, −38, −315), dünne Voxel 1.117 → 869 → 631 → 202 (−248, −238, −429) und Voxel ξ < 3 mm (−0,18, −0,18, −0,26 Prozentpunkte) haben den größten Schritt zwischen 25 und 50. Die Netzschwelle unterscheidet sich (0,5000 bei x = 0 und 10, 0,477 bei 25 und 50) und kann den Schritt 10 → 25 im Netzmaß mitverursachen.
2. **Die Umschaltung bei x = 10 und 25 verhindert die dünnen Stellen nicht**: die dünnen Voxel stehen beim Umschalten bei 255 bzw. 653 und **steigen** danach (x = 10: 255 → 1.481 nach 25, 1.595 nach 50 Iterationen; x = 25: 653 → 1.213 nach 25 Iterationen) und fallen erst danach langsam (869 bzw. 631 am Ende).
   Dabei sinkt der Grauanteil (74,8 → 24,0 % bei x = 10 bis It. 34, 59,2 → 20,1 % bei x = 25 bis It. 49); der Anstieg tritt auch bei v0 mit der Binarisierung auf (v0: 1.012 bis 1.265 zwischen It. 74 und 124). **Bei x = 50 ist es umgekehrt:**
   1.119 dünne Voxel beim Umschalten, 175 nach 25 b1n-Iterationen (−84 %), danach 239 / 235 / 202. b1n **baut** die vom v0-Vorlauf angelegten dünnen Stellen bei x = 50 also ab; bei x = 10 und 25 ist nichts angelegt, was abgebaut werden könnte, und was später entsteht, verhindert b1n **nicht**.
3. **Die Ausschläge von c werden mit x kleiner**: β 2 → 4 bei It. 50: ×59,7 (x = 0), ×37,8 (10), ×6,4 (25); β 4 → 8 bei It. 75: ×5,3, ×1,31, ×1,10, ×1,01 (x = 50). Die Umschaltung selbst gibt den Ausschlag ×1,4 (x = 10), ×4,3 (25), ×184 (50).
   Bei x = 10 wird die Anfangsschranke so gesetzt, dass V_dil und V*_dil fast gleich sind (0,5489 gegen 0,5496) und die Stauchung entfällt; bei x = 25 und 50 steht die Anfangsschranke bei 0,654 / 0,656, weit über der späteren, und die Stauchung (It. 35 bzw. 60) gibt eigene Ausschläge (c 31 bzw. 184).
4. **`c binär` ist nicht monoton in x**: +1,12 % (x = 10), +4,84 % (0), +6,05 % (50), **+9,11 %** (25). Bei x = 25 ist der Preis am höchsten, bei x = 10 am niedrigsten, obwohl die Wirkung auf die dünnen Stellen dort fast fehlt. IoU der Endentwürfe gegen v0 0,70 (x = 10), 0,73 (25), 0,83 (50);
   die Entwürfe von x = 0 und 10 ähneln sich (IoU 0,855), die von x = 25 und 50 (0,809). Ob der Unterschied in `c binär` systematisch oder Streuung des Wegs ist, ist mit einem Lauf je Konfiguration nicht zu sagen.
5. **Zeit**: x = 10 gleich schnell wie der Vollauf (22 s je Iteration), x = 25 mit 26 s langsamer (CG 16 gegen 10, Systemlast höher); der Abgleich (32 s) lief mit `ero` und ist nicht vergleichbar. Rückfälle 0, Speicherspitze Kind 6,3 GB, Wache ohne Abbruch.
6. Betriebsbefund: Die Endbewertung eines frühen Vorlaufs (x = 10) kostet 28 Minuten, weil der Löser für `c binär` am binarisierten Frühzustand 2.000 Iterationen läuft und scheitert; für Vorläufe, die nur einen Checkpoint liefern sollen, ist eine Option „keine Endbewertung“ im Spike sinnvoll (nicht gebaut).

**[A], bleiben stehen (nicht geprüft):**

- **Was „x“ hier eigentlich ändert.** x ändert gleichzeitig Grauanteil (74,8 / 59,2 / 28,2 %), p (1,5 / 2,0 / 3,0), β (1 / 2 / 4), das Volumenverhältnis V_dil zu V_int und damit die Anfangsschranke V*_dil (0,550 / 0,654 / 0,656) und die Zahl der dünnen Voxel beim Umschalten (255 / 653 / 1.119).
  x = 50 ist der einzige Punkt, an dem bei der Umschaltung p = 3 erreicht ist und die β-Stufe 4 beginnt. Ob die Reife (Grauanteil), die Stufe (p, β), die Anfangsschranke oder die Menge der vorhandenen dünnen Voxel wirkt, ist aus diesen Läufen **nicht trennbar**.
- **Schwellwert zwischen 25 und 50 oder stetiger, konvexer Verlauf:** vier Punkte (0, 10, 25, 50) lassen beides zu; ein Punkt zwischen 25 und 50 (z. B. 37 oder 40) und einer darüber (z. B. 75) würde es entscheiden. Die Maße sind sich über den Ort des größten Schritts nicht einig (Netzfläche 10 → 25, Stellen und dünne Voxel 25 → 50).
- **Der Abgleich bei x = 50 mit `aus` statt `ero`** ist nicht gemessen; der Unterschied ero/aus war im Vollauf +8 % (Netzfläche) und im 2-mm-Lauf uneinheitlich. Die Wirkung bei x = 50 ist gegen 0,0605 % / 43 so groß, dass ein Festigkeitseinfluss sie kaum erklärt (Gewissheit: mittel).
- **Mechanismus**, warum b1n von einem v0-Zustand bei x = 50 Wände abbaut, bei x = 10/25 nicht: Deutung (nicht belegt): b1n entfernt dünne, bereits binäre Wände, indem die Erosion sie steifigkeitsarm macht und das Volumen auf die dickeren Stellen umlenkt; in einem grauen Zustand gibt es noch keine binären Wände, die diesen Druck erfahren.
- Signifikanz (ein Lauf je Konfiguration; `c binär` springt zwischen Läufen um bis zu 9 %), andere Bauteile, andere h (bei 2 mm wirkt b1n schon von Iteration 0 an; dort ist x möglicherweise gar nicht nötig), die Binarisierungsschwelle (0,5000 gegen 0,477) als Beitrag zum Netzmaß.

### Antworten

- **(a) Ist die Wirkung eine Funktion von x (je später, desto besser)? Ja, monoton, aber nicht linear** (gemessen; Gewissheit hoch für „monoton über die vier Punkte“, mittel für „Funktion von x allein“, weil x Stufe, Grau und Anfangsschranke mitverändert). Netzfläche 1,236 → 1,117 → 0,517 → 0,0605 %;
  dünne Voxel 1.117 → 869 → 631 → 202. Einen scharfen Schwellwert zeigt die Messung nicht: bis x = 25 wirkt b1n nur teilweise (Fläche gegen den Vollauf −58 %, aber Stellen kaum, 358 gegen 365 bei v0), erst bei x = 50 vollständig (Stellen −88 % gegen v0). Ob es zwischen 25 und 50 springt, ist nicht entschieden; im Netzmaß liegt der größte Schritt bei 10 → 25, in Stellen und dünnen Voxeln bei 25 → 50.
- **(b) Hilft die Umschaltung nur gegen die schon angelegten dünnen Stellen? Nach diesen Läufen überwiegend ja** (gemessen am Verlauf, Gewissheit mittel). Bei x = 50 werden 1.119 angelegte dünne Voxel auf 175 abgebaut (−84 % in 25 Iterationen). Bei x = 10 und 25 sind beim Umschalten wenige da (255 / 653) und es entstehen danach
  mehr (1.481 / 1.213): b1n verhindert das Entstehen in der Verfestigungsphase nicht. Das ist dasselbe Muster wie im Vollauf (3.164 bei It. 24 → 1.505 bei It. 49). Offen: ob b1n das Entstehen **verlangsamt** (x = 10 und 25 enden unter v0 und x = 0, aber ohne Wiederholung nicht von der Streuung zu trennen).
- **(c) Was kostet der Hybrid? Zeit: nichts Messbares bei x = 10** (22 s je Iteration wie der Vollauf), +19 % bei x = 25 gegen x = 10 (CG 16, Last nicht getrennt); gegenüber v0 (34 s mit Festigkeit `mittel`) ist b1n ohne Festigkeit billiger. **`c binär`: +1,1 % (x = 10), +9,1 % (25), +6,05 % (50)**, nicht monoton; Vollauf +4,8 %.
  **Ausschlag bei der Umschaltung: ×1,4 (x = 10), ×4,3 (25), ×184 (50, c 1.954, G 65,9 im ero-Abgleich)**, dazu die Stauchungsausschläge (c 31 bei x = 25, 184 bei x = 50) und der β-Wechsel bei It. 50 (×38 / ×6,4). Der wirksame Punkt x = 50 ist also auch der mit dem größten Ausschlag. Gewissheit: hoch für die Zahlen, keine für die Wiederholbarkeit.
- **(d) Welcher Umschaltpunkt wäre für den Einbau vernünftig? Mit diesen Messungen nur x = 50 (also b1n erst ab der Stufe p = 3, β = 4, nach dem v0-Vorlauf)**: er ist der einzige getestete Punkt mit voller Wirkung (Netz 0,0605 % / 43, Voxel −87 %). Er ist aber nur einmal und mit `ero` gemessen, und
  er kostet den großen Ausschlag (c 1.954 in der ersten Iteration, 184 bei der Stauchung). Vor dem Einbau offen und mit Messung zu entscheiden **[A]**: (1) x = 50 mit `aus` wiederholen (Festigkeit als Ursache ausschließen, rund 55 min); (2) einen Punkt zwischen 25 und 50 (z. B. 40) und einen darüber (75) messen, um Schwelle und Verlauf zu kennen
  (je rund 1 h); (3) prüfen, ob eine sanfte Umschaltung (V*_dil gleich dem aktuellen V_dil statt Gl. 13 aus V_int, b1n erst nach der Stufe β = 4) den Ausschlag nimmt, ohne die Wirkung zu verlieren; (4) bei einer Wiederholung die Streuung von `c binär` (+1 % bis +9 %) schätzen. Die Entscheidung bleibt beim Nutzer.
  **Nicht getrennt von zwei Läufen (je Konfiguration einer):** Reife gegen Stufe (p, β) gegen Anfangsschranke gegen Menge angelegter dünner Voxel; Streuung von Netzmaß und `c binär`; Einfluss der Binarisierungsschwelle auf den Netzvergleich.

### Was nicht mehr unbesehen gilt

- „Hybridlauf ist der gezielte Test (unten)“ und Vorschlag 1 im Abschnitt „Anfangsschranke bei 1 mm und Vollauf bei 1,5 mm“ (Hybridläufe x = 25 und 10): **ausgeführt**, Ergebnis oben; der Wechselzeitpunkt, ab dem b1n „nicht mehr beseitigt“, liegt **nicht** zwischen 0 und 25 als Sprung, sondern die Wirkung wächst mit x und ist erst bei 50 vollständig.
- „Die Fortsetzung ab It. 50 beseitigt die dünnen Stellen, der Vollauf nicht“ (Abschnitte „Vollauf b1n und R_xy = 3 mm“, „1-mm-Vollauf b1n ohne Festigkeit“, „Anfangsschranke bei 1 mm …“): als Eigenschaft von b1n allein **nicht mehr haltbar**; die Wirkung hängt vom Zustand ab, in dem b1n beginnt. Die Aussagen „b1n wirkt wie b1“ (Abschnitt „Abgleich von Variante B bei 1 mm“,
  Netzanteil −92 %) gelten **nur für die Fortsetzung ab It. 50** (v0-Zustand, p = 3, β = 4), nicht für b1n als Verfahren ab Iteration 0 oder ab 10/25.
- „b1n von Iteration 0 an: Entscheidung des Nutzers, b1n einzubauen“ (Stand 04.11.2026 im Memory und in den Abschnitten zum Vollauf): der Einbau als Verfahren von Iteration 0 an erreicht bei 1 mm die gemessene Wirkung des Abgleichs nicht; ein Einbau müsste den Umschaltpunkt (und den Ausschlag dabei) festlegen. Entscheidung beim Nutzer.
- Die Deutung der Ausschläge an den β-Wechseln als Eigenschaft von b1n allein: sie werden mit späterem Umschalten kleiner (β 2 → 4: ×59,7 / ×37,8 / ×6,4; β 4 → 8: ×5,3 / ×1,31 / ×1,10 / ×1,01); der Ausschlag hängt vom Zustand beim β-Wechsel mit ab (Mechanismus weiter [A]).
- „Grobe Auflösung (2 mm) wirkt von Iteration 0 an, 1 mm nicht, also R/h“: bleibt offen; neu ist nur, dass bei 1 mm die Reife zum Zeitpunkt des Beginns von b1n wirkt, was auch den 2-mm-Befund (wirkt ab 0) anders einordnen kann (Grund offen).

### Vorschlag für den nächsten Schritt (nichts umgesetzt)

1. x = 50 mit `--festigkeit aus` (Wiederholung, rund 55 min, v0-Vorlauf vorhanden): trennt Festigkeit von Reife und schätzt die Streuung gegen 0,0605 % / 43.
2. x = 40 und x = 75 mit `aus` (je rund 1 h, Vorläufe 20 bis 40 min; für den Vorlauf `--ohne-netz` bleibt die Endbewertung mit `c binär` ein Zeitfresser, besser Spike-Option „keine Endbewertung“, Opus): Schwelle oder Verlauf zwischen 25 und 75.
3. Sanfte Umschaltung als Spike-Option (V*_dil beim ersten Aufruf = V_dil aktuell, kein Gl.-13-Sprung; Opus), danach x = 50 erneut: nimmt den Ausschlag, ohne die Wirkung zu verlieren?
4. Erst danach entscheidet der Nutzer, ob und wo b1n eingebaut wird (Konzeptformel R_xy bleibt bis dahin unberichtigt).

### Durchsicht

1. **Analyse.** *Gemessen:* alle Zahlen oben (vier Läufe, `abgleich.jsonl`, IoU aus `x_ende.npy`; Vorläufe bitgleich). Die Wirkung von b1n bei 1 mm ist eine monotone, nichtlineare Funktion des Umschaltpunkts; bei x = 10 und 25 nur teilweise; das Entstehen
   dünner Stellen in der Verfestigung verhindert b1n nicht. *[A], bleiben stehen:* Reife gegen Stufe gegen Anfangsschranke (nicht getrennt), Schwelle zwischen 25 und 50, x = 50 mit `aus`, Mechanismus des Abbaus, Streuung, andere h und Bauteile, Binarisierungsschwelle. *Gilt nicht mehr unbesehen:* siehe „Was nicht mehr unbesehen gilt“.
2. **Aufräumen.** Spike und Produktcode unverändert (`git diff --stat -- src spikes` leer). Scratchpad-Skripte (`hybrid_v.ps1`, `hybrid_h.ps1`, `hybrid_rest.ps1`, `hybrid_auswerten.py`, `hybrid_detail.py`, `hybrid_iou.py`, `hybrid_vorlauf_vgl.py`) und die Rohdaten unter `scratchpad\hybrid_v10`,
   `hybrid_b10`, `hybrid_v25`, `hybrid_b25` gehen verloren; die Zahlen stehen hier (die Checkpoints `hybrid_v10`/`hybrid_v25` wären Startpunkte für weitere Läufe und bleiben bis dahin liegen). Keine überholten Abschnitte geändert; Rückverweise stehen oben unter „Was nicht mehr unbesehen gilt“.
3. **Optimierung.** Keine (nichts geändert). Nebenbefund: die Endbewertung des 10-Iterationen-Vorlaufs kostet 1.693 s (Löser scheitert an freien Inseln), die des 25-Iterationen-Vorlaufs 87 s; eine Option „ohne Endbewertung“ im Spike würde bei jedem Vorlauf dieser Art 1,5 bis 28 Minuten sparen (nicht gebaut, nur gemessen).
4. **Richtigkeit.** Produktcode und Spike unverändert; vier Läufe Rückgabewert 0, Wache ohne Abbruch, Rückfälle 0, Vorläufe bitgleich zum vorhandenen Vorlauf. Zahlen aus den JSONL-Dateien und den Skriptausgaben; Prozentwerte und Verhältnisse gerechnet (Referenz v0 bzw. Vollauf).
   `pytest`, `ruff` nicht gelaufen, weil kein Code geändert wurde. Keine Konzeptänderung; die Berichtigung von R_xy = d_min/0,59 steht weiter aus.

## Mindestgröße: Morphologie nach der Optimierung (Messung, 04.11.2026)

Anlass: Nach den Hybridläufen oben wurde Variante B **nicht eingebaut**. Der Nutzer hat stattdessen den zuvor vorgeschlagenen Weg 3
freigegeben: dünne Stellen erst am fertigen Entwurf morphologisch entfernen oder verdicken und das Ergebnis nachweisen. Frage: Beseitigt
das die Beanstandung bei 1 mm, ohne die Optimierung zu verändern, und was kostet es an Volumen und Nachgiebigkeit? Spike
`spikes/morphologie_nachbearbeitung.py`, fünf neue geometrische Tests in `tests/test_morphologie_nachbearbeitung.py`. Produktcode und Konzept
unverändert.

### Weg und Eingaben

Ausgang ist der vorhandene v0-Endentwurf aus `abgleich_1mm/v0` (150 Iterationen, β = 16), nicht ein neuer Optimierungslauf. Die Kette und die
Schwelle wurden reproduziert: 0,477574066; c binär 8,738403 und Netz < 3 mm 0,7170 % / 365 Stellen stimmen mit der Referenz oben überein.

Binarisiert wird mit genau dieser Produktschwelle. Die Scheibe hat Radius d_min/2 = 1,5 mm und wirkt je XY-Schicht auf einem achtfach
verfeinerten Raster; beim Rückskalieren muss mindestens die halbe Voxelfläche Material enthalten. `entfernen` ist die morphologische Öffnung.
`verdicken` dilatiert nur die bei der Öffnung entstehenden Reste und vereinigt sie mit dem ursprünglichen Material. Leere Elemente bleiben leer,
feste werden auf 1 gesetzt. Danach laufen Taubin, Bettebenenschnitt und CAD-Boolean auf dem unveränderten Produktweg. Eine ungeglättete
Ausweichvariante wurde ausdrücklich **nicht** als Ergebnis gewertet.

Voxelmaße: `spikes/beanstandungen.py`, Öffnung mit 3 mm auf demselben achtfach verfeinerten Raster. Die Netzprüfung nutzt
`finde_duenne_stellen` und `pruefe_bruecken`. Der Netznachweis nutzt fTetWild, 2-mm-Tetraeder und PARDISO. `so` enthält kein pypardiso; der
vorhandene Paketpfad aus `so_pardiso_venv` wurde in `so` nachgeladen und `PYPARDISO_MKL_RT` auf dessen `mkl_rt.3.dll` gesetzt. Ein kleiner
Gleichungslöser-Test gegen die bekannte Lösung bestand vor der Messung. Ein Nachweis mit SuperLU war zuvor am Speicher gescheitert und wird
nicht verwendet. Rohdaten: `ergebnisse/morphologie_1mm_pardiso` (Basis) und `ergebnisse/morphologie_1mm_varianten` (beide Varianten und
Voxelbewertung).

### Ergebnis

| | v0 Basis | entfernen | verdicken |
|---|---:|---:|---:|
| Volumen aktive Voxel | 0,496560 | 0,492380 (**−0,84 %**) | 0,531966 (**+7,13 %**) |
| Materialvoxel, ganzes Gitter | 139.957 | 138.826 | 149.535 |
| dünne Voxel, Öffnung 3 mm | 1.251 | **0** | 1.250 |
| Restfläche / Stellen im Voxelmaß | 1.088,95 mm² / 189 | 0 / 0 | 998,69 mm² / 397 |
| c binär | 8,7384 | **74.335,6** | 8,3553 (−4,38 %) |
| Produkt-Netzerzeugung | erfolgreich | **gescheitert** | **gescheitert** |
| Netz < 3 mm / Stellen | 0,7170 % / 365 | nicht messbar | nicht messbar |
| Brücken | 1 | nicht messbar | nicht messbar |
| c am fertigen Netz | 9,0359 N·mm | nicht gerechnet | nicht gerechnet |
| Auslastung am Netz | 0,04950 | nicht gerechnet | nicht gerechnet |

Bei beiden Varianten bricht `zu_netz` nach der Taubin-Glättung beim Abschneiden an der Bettebene 0 mm ab, weil das Netz dann nicht geschlossen
ist. Deshalb gibt es für sie weder ein gültiges STL noch Netzmaße oder einen Tetraedernachweis. Die Werte „c binär“ und Voxelöffnung beschreiben
nur das veränderte Voxelmodell, **kein nachgewiesenes Bauteil**. Das Entfernen erhöht c um den Faktor rund 8.506; das ist ein praktisch
zusammenhangsloses/tragfähigkeitsloses Modell, keine Steifigkeitskosten im üblichen Sinn. Die Lösung dauerte dabei 485 s (v0: 37 s, Verdicken:
23 s), was den schlechten Zustand zusätzlich anzeigt.

Zur Diagnose von `entfernen`: Rohnetz und Taubin-Netz **vor** dem Bettebenenschnitt sind jeweils wasserdicht, bestehen aber aus drei Körpern;
neben dem Hauptkörper zwei kleine Körper mit je 22,128 mm³. Das ungeglättete Netz lässt sich an der Bettebene schneiden und bleibt dabei
wasserdicht; das geglättete nicht. Ob bei `verdicken` dieselbe Ursache im Detail vorliegt, wurde nicht weiter untersucht; gleich ist nur Ort und
Meldung des Abbruchs. Die reine Morphologie samt gescheitertem Netzversuch dauerte 9,8 s (Entfernen) und 17,4 s (Verdicken). Es gibt keine
Iterationskosten; daraus folgt aber keine Aussage über die Gesamtkosten eines brauchbaren Verfahrens, weil beide Endnetze fehlen.

### Befund

**Gemessen, ein vorhandener Entwurf, deterministische Voxel- und Oberflächenerzeugung:**

1. **Entfernen beseitigt die dünnen Voxel vollständig, zerstört aber die tragende Aufgabe und erzeugt auf dem Produktweg kein gültiges Endnetz.**
   Die Null bei der Voxelöffnung ist nach demselben morphologischen Prinzip erwartbar und kein Druckbarkeitsnachweis.
2. **Das gewählte gezielte Verdicken löst das geometrische Problem im Voxelmaß kaum:** 1.250 statt 1.251 dünne Voxel, Restfläche nur −8,29 %,
   Zahl der Restgebiete 397 statt 189. Gleichzeitig wächst das aktive Volumen um 7,13 %. Das um 4,38 % kleinere c gilt nur am Voxelmodell und
   ist ohne gültiges Netz kein belegter Vorteil des gedruckten Bauteils.
3. **Damit ist auch Weg 3 in dieser einfachen Form nicht einbaureif.** Die ursprüngliche Beanstandung bleibt bei v0: 0,717 % der geschnittenen
   Netzfläche unter 3 mm, 365 Stellen und eine Brücke. Der Basisnachweis selbst läuft (c = 9,0359 N·mm, Auslastung 0,04950).

**[A], bleiben stehen / nicht gemessen:** andere Morphologien oder Radien, Netzreparatur nach der Morphologie, ein anderer Bettebenenschnitt,
Wiederanpassung der Zielmasse, andere Bauteile und Voxelkanten. Die Messung sagt nicht, dass jede nachträgliche Reparatur unmöglich ist; sie
widerlegt nur die beiden hier festgelegten einfachen Operationen als direkt verwendbaren Weg. fTetWild-Streuung ist für den Vergleich der
Varianten nicht entscheidend, weil bei ihnen kein Tetraedernetz entstand; die Basis hat einen Nachweis, keine Wiederholung.

### Durchsicht

1. **Analyse.** *Gemessen:* Reproduktion der v0-Referenz, Voxelmaße, c binär, die Abbrüche der Netzerzeugung, Basis-Netzprüfung und
   Basis-Tetraedernachweis, Körperdiagnose bei `entfernen`. *[A]:* mögliche Reparaturverfahren und Übertragbarkeit; die Detailursache bei
   `verdicken`. *Gilt nicht mehr unbesehen:* die bisher nur vorgeschlagene nachträgliche Morphologie ist jetzt in zwei einfachen Formen gemessen;
   ihre Wirkung auf dünne Voxel allein darf nicht als Erfolg gelesen werden.
2. **Aufräumen.** Kein Produktcode und keine Änderung an den B-Spikes. Die unvollständigen Ausgabeordner der drei fehlgeschlagenen
   Skriptanläufe wurden entfernt; die vollständige Basis und die abschließende Variantenmessung bleiben unter `ergebnisse/`. Keine neue
   Abhängigkeit; die beschädigte NumPy-Ablage der alten PARDISO-Umgebung wurde nicht verändert.
3. **Optimierung.** Keine Optimierung am Produkt. Die Morphologie benötigt keine Optimierungsiterationen; Zeiten oben sind Messungen des Spikes,
   keine begründete Schätzung für einen erfolgreichen Produktablauf.
4. **Richtigkeit.** Fünf neue Geometrietests bestanden; sie decken Entfernen einer Ein-Voxel-Wand, Verdicken, unveränderte Eingabe sowie feste
   und leere Zonen ab. Der reale Ablauf reproduzierte die Referenzwerte. `ruff check` und `ruff format --check` für das ganze Projekt sauber
   (324 Dateien formatiert). Vollständige Suite: **2.575 bestanden, 1 übersprungen** in 521 s; der übersprungene Test benötigt pypardiso in
   `so`. Nach der Pytest-Zusammenfassung erscheinen noch Qt/OpenGL-Abbruchmeldungen beim Aufräumen der Fensterobjekte, der
   Prozess endet mit Rückgabewert 0. Gezielte Durchsicht gegen das Konzept: Die Nachbearbeitung bleibt ein Spike; Zonen und
   Druckkoordinaten bleiben erhalten, Masse würde aus dem fertigen Netz kommen. Da dieses bei beiden Varianten fehlt, werden bewusst keine
   Netz- oder Festigkeitswerte erfunden.

## Mindestgröße: Netzabbruch der Morphologie gelöst (Messung, 04.11.2026)

Anlass: Im vorherigen Abschnitt scheiterten beide Morphologievarianten nach Taubin am Bettebenenschnitt. Der Nutzer hat die Ursache und eine
mögliche Lösung angefragt. Die Untersuchung bleibt im selben Spike; Produktcode und Optimierung sind unverändert.

### Ursache und Lösung

Die Taubin-Glättung zieht bei Basis, Entfernen und Verdicken 566, 537 bzw. 668 Knoten unter die Bettebene (mindestens z = −0,1295 / −0,1295 /
−0,1192 mm). Der Produktweg schneidet diese gekrümmte Unterseite anschließend ab und trianguliert die Schnittkante neu. Bei den beiden veränderten
Netzen ist das Ergebnis davon nicht mehr geschlossen; bei der Basis gelingt es. Welche einzelne Schnittkonstellation in trimesh dabei versagt, ist
nicht weiter zerlegt. Der unmittelbare Auslöser ist damit lokalisiert, der interne Grund der fehlgeschlagenen Deckeltriangulierung nicht behauptet.

Getestete Lösung im Spike: Zuerst das ungeglättete, geschlossene Netz an der Bettebene bilden, dann Taubin in zehn Einzelschritten und nach jedem
Schritt alle ursprünglichen Bett-Knoten auf ihre Ausgangskoordinaten zurücksetzen. Es gibt keinen nachträglichen Bettebenenschnitt mehr. Danach
werden lose Nebenkörper ausdrücklich gemessen und nur der größte zusammenhängende Körper weitergereicht; erst dann folgt der unveränderte
CAD-Boolean. Diese Hauptkörperregel ist eine **Heuristik des Spikes**, keine allgemein sichere Produktregel: Bei einem anderen Bauteil könnte ein
kleinerer Körper absichtlich geschütztes Material enthalten.

Mit dieser Behandlung sind Basis, Entfernen und Verdicken vor dem CAD-Schritt wasserdicht und beginnen exakt bei z = 0. Entfernen hat vor der
Bereinigung drei Körper; die beiden Nebenkörper messen je 7,991 mm³. Verdicken hat sechs; fünf Nebenkörper haben zusammen nur 0,000274 mm³ und
sind nahezu degeneriert. Nach Bereinigung und CAD haben alle drei Endnetze genau einen Körper.

Ein eigener Fehler im ersten Lauf mit fixiertem Bett wurde gefunden und verworfen: Die Spike-Hilfsfunktion las die kontinuierliche Basisdichte mit
`dtype=bool` und machte jede positive Restdichte zu vollem Material. Dadurch hatte die Basis 275.664 mm³ vor dem CAD-Schritt. Diese Basiswerte aus
`ergebnisse/morphologie_1mm_bettfix` sind **ungültig und werden nicht benutzt**. Ein Regressionstest mit Zwischendichte 0,4 unter der Schwelle 0,5
fängt die Umwandlung jetzt ab; die korrigierte Basis hat 139.964 mm³ vor dem CAD-Schritt. Die binären Varianten waren von diesem Fehler nicht
betroffen.

### Vollständige Ergebnisse mit fixiertem Bett

Referenz ist hier die **Basis mit derselben fixierten Bettglättung**, nicht die alte Produktbasis. Basis und Verdicken wurden ohne die
vorbereitende Netzvergröberung nachgewiesen, weil diese die verdickte Haut öffnete; fTetWild vernetzte die geschlossene Originalhaut direkt. Bei
Entfernen war die Vergröberung erfolgreich (99.776 auf 23.342 Dreiecke, Volumen +0,001 %). Alle Nachweise mit 2-mm-Tetraedern und PARDISO.

| | Basis, Bett fixiert | entfernen | verdicken |
|---|---:|---:|---:|
| Netzvolumen | 139.713,49 mm³ | 137.540,07 mm³ (−1,56 %) | 149.010,83 mm³ (**+6,65 %**) |
| Netz < 3 mm | 0,6385 % | 0,1813 % (**−71,6 %**) | 0,2415 % (**−62,2 %**) |
| dünne Stellen | 307 | 96 | 172 |
| Brücken | 1 | **5** | **0** |
| c am Netz | 9,04550 N·mm | 9,08054 N·mm (+0,39 %) | 8,63697 N·mm (**−4,52 %**) |
| Auslastung am Netz | 0,04993 | 0,04979 | 0,04917 |
| entfernte Nebenkörper / deren Volumen | 0 / 0 | 2 / 15,983 mm³ | 5 / 0,000274 mm³ |
| Netz geschlossen, ein Körper | ja | ja | ja |
| Tetraeder / Nachweiszeit | 190.403 / 290 s | 184.372 / 262 s | 207.857 / 292 s |

Die fixierte Bettglättung allein verändert gegenüber der alten Produktbasis die Netz-Nachgiebigkeit von 9,03588 auf 9,04550 N·mm (+0,106 %, innerhalb
der bekannten fTetWild-Streuung von ±0,16 %), das Netzvolumen um −0,303 % und die dünne Fläche von 0,7170 auf 0,6385 % (−10,95 %; 365 auf 307
Stellen). Die Basis ist also nicht nur geometrisch repariert, sondern bleibt in ihrer Steifigkeit gegenüber dem bisherigen Nachweis vergleichbar.

### Antwort und verbleibende Grenzen

**Ja, der Netzabbruch ist gelöst.** Fixierte Bett-Knoten, ausgewiesene Entfernung loser Nebenkörper und – wo nötig – Verzicht auf die fehlerhafte
Vergröberung liefern drei geschlossene, einzelne und vollständig nachgewiesene Endnetze.

Damit wird auch die frühere Deutung des Entfernens korrigiert: Das extreme c = 74.335,6 galt für das **unbereinigte** Voxelmodell mit losen
Körpern. Das bereinigte und nachgewiesene Hauptnetz hat c = 9,0805, also nur +0,39 % gegen seine Basis. Entfernen ist damit nicht mehr als generell
untragfähig zu bezeichnen; es erzeugt in diesem Fall aber fünf statt einer Brücke und lässt 0,1813 % dünne Netzfläche zurück.

Verdicken ist jetzt ein messbarer Kandidat: Es reduziert die dünne Fläche um 62 %, beseitigt die Brücke und macht das Netz um 4,52 % steifer. Der
Preis ist +6,65 % Volumen/Masse gegen die gleich behandelte Basis. **Unterschied zu B:** Dort war die Richtung schlechtere Steifigkeit bei etwa
gleichem Volumen; hier wird mehr Material hinzugefügt. Einen direkten Einbau-Vergleich bei gleicher Zielmasse gibt es noch nicht.

Weiterhin nicht belegt: Wiederholungen gegen die fTetWild-Streuung (je Variante ein Netz), andere Bauteile, andere Radien, die allgemeine Sicherheit
der Hauptkörperregel und ein Produktverfahren mit wieder erreichter Zielmasse. Die Ergebnisse rechtfertigen einen weiteren Spike oder eine
Produktentscheidung, keinen stillen Einbau.

Rohdaten: korrigierte Basis und Verdicken in `ergebnisse/morphologie_1mm_bettfix_neu`; Entfernen in `ergebnisse/morphologie_1mm_bettfix`. Die
dortige Basis aus dem verworfenen Typfehler ist nicht Teil dieser Tabelle.

### Durchsicht

1. **Analyse.** *Gemessen:* Bettbewegung, Wasserdichtheit, Körper und deren Volumen, alle Netz- und Nachweiswerte oben. *[A]:* die interne
   Detailursache der trimesh-Deckeltriangulierung, allgemeine Sicherheit der Hauptkörperwahl, Übertragbarkeit und statistische Signifikanz.
   *Gilt nicht mehr unbesehen:* „Entfernen zerstört den Lastpfad“ aus dem vorherigen Abschnitt gilt nur vor der Bereinigung; das Endnetz ist
   nachgewiesen. Die erste Basis mit fixiertem Bett ist wegen des bool-Typfehlers verworfen.
2. **Aufräumen.** Keine neue Abhängigkeit, kein Produktcode. Die Optionen `--feste-bettglaettung`, `--ohne-vergroebere` und `--varianten` bleiben
   im Spike dokumentiert. Fehlgeschlagene Zwischenläufe werden nicht als Messwerte verwendet.
3. **Optimierung.** Keine Produktoptimierung. Die Glättung läuft mit einem einmal aufgebauten Laplace-Operator; gemessen wurde die Lösung der
   Netzfehler, nicht eine Laufzeitverbesserung.
4. **Richtigkeit.** Acht Spike-Tests grün: zusätzlich zu den fünf geometrischen Tests plane Bettglättung, Hauptkörper-Bereinigung und Schutz von
   Zwischendichten. `ruff check` und `ruff format --check` für das Projekt sauber. Der reale Ablauf erzeugte und vernetzte alle drei Endnetze;
   Erreichbarkeit von zwei Lagern und Kraft ist in allen unter 0,000011 mm. Vollständige Suite nach dem Netzfix:
   **2.578 bestanden, 1 übersprungen** in 520 s; der übersprungene Test benötigt pypardiso in `so`.

## Mindestgröße: Verdicken mit angepasster Zielmasse (Messung, 04.11.2026)

Anlass: Das Verdicken im Abschnitt zuvor senkte die dünne Fläche um 62 % und c um 4,52 %, vergrößerte aber das Netzvolumen um 6,65 %. Der
Nutzer hat als Nächstes den Vergleich bei gleicher Zielmasse freigegeben. Neue Spike-Option `--ziel-anpassen` mit
`--varianten verdicken --feste-bettglaettung`. Die Binarisierungsschwelle vor dem Verdicken wird gesucht; die Zielvorgabe bleibt unverändert
140.887,5 mm³. Produktcode und Optimierung unverändert.

Die Suche wertet 14 Schwellen aus und protokolliert jedes fertige Netzvolumen. Gewählt ist die nächstbeste Schwelle **0,9571804717** (statt
0,4775740662): 140.885,608 mm³, also **−0,00134 %** vom Ziel. Dabei dauern Morphologie und alle Netzaufbauten zusammen 255 s; es ist keine
Optimierungsiteration, aber auch kein kostenloser Schritt. Das Endnetz ist geschlossen, ein Körper; zwei nahezu volumenlose Nebenkörper wurden
entfernt (zusammen 3,1e-10 mm³).

| | Basis, Bett fixiert | Verdicken ohne Ausgleich | Verdicken mit Zielvolumen |
|---|---:|---:|---:|
| Netzvolumen | 139.713,49 mm³ | 149.010,83 mm³ | 140.885,61 mm³ |
| Netz < 3 mm | 0,6385 % | 0,2415 % | **0,5429 %** |
| dünne Stellen | 307 | 172 | **295** |
| Brücken | 1 | 0 | **1** |
| c am Netz | 9,04550 N·mm | 8,63697 N·mm | **9,01896 N·mm** |
| Auslastung am Netz | 0,04993 | 0,04917 | 0,05040 |

Gegen die gleich behandelte Basis sinkt bei angepasster Zielmasse die dünne Fläche nur noch um **14,97 %**, die Stellenzahl um 3,91 % und c um
**0,293 %**. Gegen die alte Produktbasis (0,7170 % / 365 / c 9,03588) sind es −24,28 % Fläche, −19,18 % Stellen und −0,187 % c. Die große
Verbesserung ohne Massenausgleich kam also überwiegend aus dem Zusatzmaterial; sie ist nicht als gleichwertiger Optimierungsgewinn zu lesen.

**Wiederholung mit zweitem fTetWild-Netz:** c = 9,00783 N·mm statt 9,01896 (−0,123 %), Auslastung 0,049945 statt 0,050400 (−0,903 %). Das liegt
innerhalb beziehungsweise am Rand der bereits bekannten Streuung (c ±0,16 %, Auslastung ±0,9 %). Der kleine Steifigkeitseffekt ist damit in seiner
Größenordnung reproduziert, aber nicht stark.

### Befund

- **Gleiche Zielmasse ist erreichbar**, mit geschlossenem Netz und vollständigem Nachweis.
- Der verbleibende Nutzen ist an diesem einen Bauteil klein: rund 15 % weniger dünne Fläche bei etwa gleicher Steifigkeit und unverändert einer
  Brücke. Das reicht nicht für einen unmittelbaren Produkt-Einbau mit neuer Regel und rund vier Minuten Suchzeit.
- Ein unabhängiges zweites Bauteil liegt im Projekt derzeit nicht vor: Alle YAML-Beispiele verwenden `examples/Test 1.step`. Eine andere Lage oder
  Konfiguration desselben STEP wird nicht als zweites Bauteil ausgegeben. Die Übertragbarkeit bleibt deshalb offen; dafür braucht es ein weiteres
  Teil oder die ausdrückliche Entscheidung für einen synthetischen Kragarm.
- Die Schwellen 0,5 im Ergebnisobjekt bezieht sich auf das bereits binäre, verdickte Feld. Die eigentlich gesuchte Ausgangsschwelle steht im
  Protokoll `ziel_anpassung` und ist oben genannt; sie darf mit 0,5 nicht verwechselt werden.

Rohdaten und Wiederholung: `ergebnisse/morphologie_1mm_zielmasse`.

### Durchsicht

1. **Analyse.** *Gemessen:* Zielvolumen, Schwellenverlauf, Netzmaße, c und Auslastung, zweite fTetWild-Rechnung. *[A]:* Übertragbarkeit auf
   andere Bauteile und ob sich die kleine Wirkung unter anderen Zielmassen oder Radien vergrößert. *Gilt nicht mehr unbesehen:* die Wirkung des
   Verdickens ohne Massenausgleich darf nicht als gleichwertiger Gewinn gegen B oder v0 verwendet werden.
2. **Aufräumen.** Kein Produktcode, keine Abhängigkeit. Die Schwellensuche und ihr Verlauf bleiben im Spike. Keine Änderung an B oder an den
   bisherigen Zielvorgaben.
3. **Optimierung.** Keine Produktoptimierung. Die Suche kostet 255 s bei 14 vollständigen Netzaufbauten; sie wird deshalb nicht als freie
   Nachbearbeitung dargestellt.
4. **Richtigkeit.** Zehn Spike-Tests grün, darunter Zieltreffer und Abbruch bei unerreichbarem Volumen. Ruff und Formatierung für das gesamte
   Projekt sauber. Der reale Lauf erreicht das Zielvolumen, beide fTetWild-Nachweise laufen. Vollständige Suite:
   **2.580 bestanden, 1 übersprungen** in 507 s; der übersprungene Test benötigt pypardiso in `so`.

## Mindestgröße: Verdicken mit Zielmasse auf drei Bauteilen (Messung, 04.11.2026)

Anlass: Der Nutzer hat einen echten Winkel als zweites Anwendungsteil geliefert; zusätzlich wurde ein kleiner synthetischer Quader-Kragarm
erzeugt. Damit lässt sich prüfen, ob die im vorigen Abschnitt kleine Wirkung des Verdickens bei gleicher Zielmasse übertragbar ist. Alle drei
Fälle verwenden v0 mit 150 Iterationen bei 1 mm Voxelkante, fixierte Bettglättung, Hauptkörper-Bereinigung, Schwellensuche auf das jeweilige
Zielvolumen und fTetWild/PARDISO. Produkt-Optimierung und Variante B bleiben unverändert.

### Eingaben und notwendige Randarbeit

**Echter Winkel (`examples/Winkel test.STEP`).** 60 × 40 × 20 mm. Die gelbe Fläche bei y = 0 ist nach Vorgabe des Nutzers zugleich Bett- und
Kraftfläche (Druckrichtung −y), die grüne Fläche bei x = 0 ist das Lager. Kraft: 100 N global −z. Ziel: 50 % Reduktion, d_min = 3 mm,
`examples/winkel_test.yaml`. Zwei 3-mm-Zonen an Lager und Last sind geschützt. Die Aufbauprüfung warnt vor **20 ungestützten Voxeln der
Lagerzone**; die Lage bleibt wie vorgegeben, für den Druck ist dort Stützmaterial zu klären.

Gelbe und grüne Ebene schneiden sich. Damit keine Kraft direkt in gesperrte Knoten läuft, wird die gelbe Lastfläche durch
`examples/Winkel_lastflaeche.stl` auf x ≥ 3 mm begrenzt. Die dafür im Konzept vorgesehene `markerdatei` war bisher nur als Auswahltyp angelegt,
aber nicht verdrahtet. `config/lesen.py` lädt sie nun relativ zur YAML-Datei und dreht das Netz mit den übrigen Auswahlobjekten ins
Druckkoordinatensystem. Ein eigener Test prüft relativen Pfad und Drehung; der reale Aufbau besteht die Prüfung mit 27.320 aktiven Elementen.

**Synthetischer Kragarm.** Quader 60 × 20 × 30 mm, 1 mm Voxel, 50 % Reduktion, d_min = 3 mm, Endlager 100 N, geschützte 3-mm-Zonen an beiden
Enden. Erzeugt durch `spikes/kragarm_morphologie.py`, 32.400 aktive Elemente. Volldesign c = 8,0839; beim Winkel c = 3,6732, beide ohne
Entartungshinweis. v0-Laufzeiten: 584 s (synthetisch) und 699 s (Winkel).

### Ergebnisse

Alle Zielvolumina werden auf höchstens 0,011 % getroffen; alle ausgewerteten Netze sind geschlossen und bestehen aus einem Körper. Die
Prozentwerte für dünne Fläche und c sind gegen die Basis mit derselben fixierten Bettglättung.

| Bauteil | dünn, Basis → verdickt | Stellen | c, Basis → verdickt | Änderung c | Zielvolumenfehler |
|---|---|---:|---:|---:|---:|
| Originalteil | 0,6385 % → 0,5429 % (**−14,97 %**) | 307 → 295 | 9,04550 → 9,01896 N·mm | **−0,29 %** | −0,0013 % |
| echter Winkel | 0,7998 % → 0,5112 % (**−36,07 %**) | 126 → 100 | 5,05440 → 5,08554 N·mm | **+0,62 %** | −0,0095 % |
| synthetischer Kragarm | 0,3806 % → 0,2722 % (**−28,49 %**) | 43 → 25 | 13,42127 → 13,65883 N·mm | **+1,77 %** | +0,0104 % |

Die Brückenzahl ist beim Winkel und im synthetischen Kragarm jeweils null, beim Originalteil eins. Die Auslastung liegt beim Winkel bei 0,1177
(Basis 0,1149) und im synthetischen Kragarm bei 0,1790 (Basis 0,1724). Die Originalmessung wurde bereits mit einem zweiten Netz bestätigt
(c = 9,00783, −0,123 % gegen ihrem ersten Nachweis); Winkel und synthetischer Kragarm haben je einen Netznachweis.

Beim Winkel scheiterte fTetWild zunächst an zwei Kanten, die vier Dreiecken zugeordnet waren. Nach dem STL-Schreiben finden sich **zwei
degenerierte Dreiecke**. Genau diese beiden zu entfernen schließt die Haut wieder, ohne Volumenänderung (19.258,173 mm³). Der Nachweis mit dieser
bereinigten Haut läuft erfolgreich. Diese Reparatur ist in der Messung dokumentiert, aber noch kein automatisierter Produktweg.

### Befund

- **Die geometrische Richtung ist übertragbar:** Alle drei Teile haben nach dem Verdicken bei gleicher Zielmasse weniger dünne Netzfläche. Die
  Größe der Wirkung variiert deutlich (15 bis 36 %).
- **Ein pauschaler Steifigkeitsgewinn ist nicht übertragbar:** c liegt zwischen −0,29 % und +1,77 %. Das Verdicken ist eine geometrische
  Nachbearbeitung mit bauteilabhängigem Preis, keine Verbesserung, die mit Materialzusatz pauschal erkauft werden darf.
- Für den Produkt-Einbau fehlen weiterhin eine sichere allgemeine Regel für Nebenkörper, die automatische Behandlung degenerierter Dreiecke und
  eine Bewertung an weiteren Bauteilen. Die drei Messungen sind ein belastbarer Machbarkeitsnachweis, keine Freigabe.

### Durchsicht

1. **Analyse.** *Gemessen:* beide neuen Aufgaben, Zielvolumina, dünne Netzflächen, Stellen, c und Auslastung; die zwei degenerierten Dreiecke
   und ihre erfolgreiche Bereinigung. *[A]:* weitere Bauteile, allgemeine Sicherheit der Nebenkörper- und Reparaturregeln, Streuung von Winkel
   und synthetischem Kragarm (je nur ein fTetWild-Netz). *Gilt nicht mehr unbesehen:* „kein zweites Bauteil vorhanden“ aus dem vorigen
   Abschnitt; jetzt liegen zwei unterschiedliche neue Fälle vor.
2. **Aufräumen.** `markerdatei` ist keine Leerstelle mehr; relative Pfade und Drehung sind an einer Stelle in `config/lesen.py` umgesetzt. Keine
   neue Abhängigkeit. Kein B-Code und keine Änderung an der Optimierungsschleife.
3. **Optimierung.** Keine Produktoptimierung. Die Suchzeiten bleiben Messwerte des Spikes und werden nicht als kostenlose Nachbearbeitung
   dargestellt.
4. **Richtigkeit.** Elf Morphologie-Tests und der Marker-Test sind grün; der echte Winkelaufbau sowie alle vier Netz-/Zielmassenmessungen liefen
   durch. Ruff und Formatierung für das Projekt sauber. Vollständige Suite: **2.582 bestanden, 1 übersprungen** in 512 s;
   der übersprungene Test benötigt pypardiso in `so`.

## Entartete Aufgabe: Überhangfilter gegen Lasteinleitung (Messung, 04.11.2026)

Anlass: Bei h = 1,5 und 1,75 mm war das Beispielbauteil entartet (c des Volldesigns 2.732 bzw. 3.550 statt rund 5,5). Die bisherige Deutung
war nur durch Ausschluss entstanden: Der Überhangfilter könnte die unterste Zeile über einem Hohlraum neben den Lastknoten entfernen. Der Nutzer
hat die direkte Prüfung und eine Behandlung freigegeben.

### Direkte Gegenprobe

Dasselbe Volldesign (x = 1 auf allen aktiven Elementen), h = 1,5 mm, β = 1; einmal die Produktkette mit Überhangfilter, einmal ohne ihn.
Gemessen mit demselben FE-Operator:

| | c des Volldesigns |
|---|---:|
| mit Überhangfilter | **2.732,235** |
| ohne Überhangfilter | **5,2752** |

Damit ist der Überhangfilter als Ursache **direkt bestätigt**, nicht mehr nur vermutet. Für die 846 Lastknoten wird die größte Dichte der
angrenzenden Elemente bestimmt. Mit dem Filter hängen **34** dieser Knoten nur an Elementen mit Dichte < 0,1; ihr Maximum ist 0,004975. Ohne den
Filter ist jeder Lastknoten an einem vollen Element (Minimum 1,0). Leere Nachbarelemente allein sind dabei ausdrücklich kein Fehlersignal.

### Behandlung: Vorabwarnung, keine automatische Änderung

`optimize/lauf.py` enthält `lastknoten_ohne_tragendes_material`: Die Entwurfskette wird einmal mit x = 1 ausgewertet, dazu die maximale
Nachbardichte je Lastknoten. Es ist **keine FE-Lösung** nötig. Die Schwelle 0,1 trennt den gemessenen Filterrest 0,004975 deutlich von vollem
Material. Je Lastfall werden die betroffenen Knoten gemeldet.

`fuehre_lauf_aus` führt die Prüfung vor der Optimierung aus und gibt eine Vorabwarnung in `Laufergebnis.warnungen` mit. Der Wortlaut nennt
Lastfall, Anzahl, Dichteschwelle, die Trennung durch den Überhangfilter und die beiden Abhilfen: andere Voxelkante oder Schutz der Lasteinleitung.
Die Optimierung selbst, Zonen und Filter bleiben unverändert. Es wird nicht automatisch Material geschützt, weil das eine Entscheidung über die
Aufgabe wäre.

Ein echter Lauf mit h = 1,5 mm und einer Iteration meldet erwartungsgemäß: „Im Volldesign hängen 34 Lastknoten in Lastfall 1 nur an Elementen
mit Dichte < 0,1 …“. Die Warnung ist damit nicht nur isoliert getestet, sondern im Lauf erreicht.

### Befund und Grenzen

- Der bisher offene Punkt ist in der Ursache beantwortet und wird nun vor dem Lauf sichtbar gemacht.
- Ob die Aufgabe stattdessen durch Schutz der Lasteinleitung oder durch eine andere Voxelkante gelöst werden soll, bleibt eine Nutzerentscheidung.
  Die Prüfung verändert keine Geometrie und verspricht keine Konvergenz.
- Andere h und andere Bauteile bleiben zu prüfen. Die Regel ist für das gemessene Volldesign klar getrennt; ein allgemeiner Schwellenwert für
  beliebige graue Entwürfe wurde nicht untersucht und ist auch nicht Zweck dieser Vorabprüfung.

### Durchsicht

1. **Analyse.** *Gemessen:* c mit/ohne Filter, 34 betroffene Lastknoten, Dichte 0,004975, die echte Warnung im Lauf. *[A]:* Verhalten bei
   anderen Bauteilen und die passende Abhilfe. *Gilt nicht mehr unbesehen:* die Ursache ist nicht mehr nur durch Ausschluss vermutet.
2. **Aufräumen.** Die Messung nutzt die Produktkette; es gibt keine zweite Herleitung des Filters. Die Erkennung liegt einmal in
   `optimize/lauf.py` und wird von `fuehre_lauf_aus` benutzt.
3. **Optimierung.** Keine Laufzeitoptimierung. Die Prüfung braucht nur eine Vorwärtsauswertung bei x = 1, keine Gleichungslösung.
4. **Richtigkeit.** Zwei neue Tests in `tests/test_optimize.py`: Ein Lastknoten mit nur weichem Nachbarelement wird erkannt; ein tragendes
   Nachbarelement genügt. Die 31 Tests der Datei sind grün, ebenso die reale Probe. Ruff und Formatierung für das Projekt sauber. Vollständige
   Suite: **2.584 bestanden, 1 übersprungen** in 509 s; der übersprungene Test benötigt pypardiso in `so`.

## Degenerierte Dreiecke automatisch entfernen (04.11.2026)

Anlass: Der Winkel-Nachweis scheiterte zunächst an zwei Kanten mit vier Dreiecken. Ursache waren zwei degenerierte Dreiecke nach dem STL-Schreiben.
Der Nutzer hat die automatische Behandlung freigegeben; die Hauptkörperregel bleibt ausdrücklich unangetastet, weil er sie später besprechen will.

`validation/am_netz.py::_lies_haut` entfernt nach dem Zusammenführen der STL-Knoten jetzt nichtdegenerierte Flächen mit
`update_faces(nondegenerate_faces())` und danach unbenutzte Knoten. Das ursprüngliche STL bleibt unverändert; bereinigt wird nur die Eingabehaut des
Nachweises. Ein neuer Test hängt an einen vollständigen Quader ein entartetes Dreieck und verlangt danach wieder genau dessen zwölf Dreiecke und acht
Knoten.

Die End-to-End-Probe verwendet das ursprüngliche `ergebnisse/winkel_test/verdicken/verdicken.stl`, nicht mehr die zuvor von Hand bereinigte Datei.
fTetWild läuft erfolgreich: c = 5,08091 N·mm, Auslastung 0,117493, 39.363 Tetraeder. Gegen die manuelle Bereinigung (5,08553 / 0,117680) sind das
−0,091 % bei c und −0,159 % bei der Auslastung, innerhalb der bekannten Streuung. Die automatische Behandlung ersetzt die manuelle Reparatur also
messbar korrekt.

Durchsicht: Gemessen ist der echte Nachweis mit dem Original-STL; keine Aussage über andere Entartungen. Keine Änderung an Hauptkörpern, Zonen,
Optimierung oder der auszugebenden STL-Datei. Keine neue Abhängigkeit. Ruff und Formatierung sauber. Vollständige Suite:
**2.585 bestanden, 1 übersprungen** in 506 s; der übersprungene Test benötigt pypardiso in `so`.

## Vorgemerkt für später: Exakte CAD-Offsetkörper und drei Ansichten (04.11.2026)

**Status: Zukunftswunsch des Nutzers, noch nicht gebaut.** Kein Code wurde dafür geändert.

### Dualer CAD-/Mesh-Pfad für Offset-Bereiche

Beim Anlegen eines Offsets an Lager, Kräften oder geschützten Bereichen sollen die betroffenen Volumina aus dem originalen STEP-Körper als eigene
CAD-Körper ausgeschnitten und zusammen mit ihrer Lage gespeichert werden. Eine zweite Kopie wird wie bisher voxelisiert und optimiert; die Bereiche
bleiben dort als geschützte Voxel erhalten. Nach der Optimierung werden die exakten CAD-Körper wieder an derselben Stelle eingesetzt.

- **STEP-Export:** Das optimierte Mesh wird als facettierte STEP-Geometrie aufgebaut und mit den exakten Offset-CAD-Körpern vereinigt. Bohrungen
  und Anschlussflächen bleiben dadurch echte CAD-Geometrie, der optimierte Anteil bleibt eine facettierte Mesh-Geometrie.
- **STL-Export:** Beide Anteile werden als Netze vereinigt und als druckbares STL ausgegeben.

Das ersetzt bei einer späteren Umsetzung die heutige Rekonstruktion geschützter Bereiche aus `zonennetz` durch die aufbewahrten exakten CAD-Körper.
Der aufwendige Teil ist der Aufbau des Faceted B-Rep und die CAD-Vereinigung in OpenCASCADE; das ist keine kleine Exportoption.

### Umschaltbare Ergebnisansicht

Die Oberfläche soll zwischen drei Ansichten wechseln können:

1. **Originalkörper** aus dem CAD,
2. **optimierter Körper als Mesh** ohne die wieder eingesetzten CAD-Offsetkörper,
3. **optimierter Körper mit den wieder eingefügten Offset-Volumina**.

Damit lassen sich Optimierungsergebnis, Originalgeometrie und die Wiedereinsetzung getrennt kontrollieren. Die Auswahl gehört zu diesem Zukunftspaket;
sie wird nicht als bereits vorhandene Funktion dargestellt.

## Funktionsbasierte statt größenbasierter Körperauswahl (04.11.2026)

Anlass: Die Morphologie behielt bisher nur den größten zusammenhängenden Körper. Der Nutzer hat die zuvor besprochene Regel freigegeben: Entscheidend
sind Lager, Kräfte und geschützte Bereiche, nicht das Volumen. Umgesetzt nur im Spike `spikes/morphologie_nachbearbeitung.py`; Produktcode und
Hauptoptimierung unverändert.

`behalte_koerper_mit_referenzen` teilt das Netz nach dem CAD-Boolean in Körper und misst je Körper den Bezug zu jeder Auswahl. Flächenauswahlen
verwenden dieselbe Erreichbarkeitstoleranz von einer halben Voxelkante; Volumenauswahlen werden an Knoten und Dreiecksmitten geprüft. Genau ein
Körper muss alle erforderlichen Bezüge enthalten. Körper ohne Bezug können entfernt werden, mit Volumen und Trefferliste im Protokoll. Liegen Lager
und Last auf getrennten Körpern, bricht der Spike mit einer klaren Meldung ab, statt den größten zu behalten.

Die Reihenfolge im Spike ist jetzt **fixierte Bettglättung → CAD-Boolean → funktionsbasierte Auswahl**. Dadurch können wieder eingesetzte CAD-Bereiche
noch zur Verbindung beitragen. Die alte Funktion `behalte_groessten_koerper` und ihr Test sind entfernt.

Zwei neue Tests: (1) Der kleinere Körper wird behalten, wenn er alle Referenzen trägt. (2) Getrenntes Lager und Last werden abgelehnt. Insgesamt
sind die 12 Tests des Spikes grün.

Alle vier bestehenden Fälle (Winkel und synthetischer Kragarm, jeweils Basis und Verdicken mit Zielvolumen) wurden neu erzeugt. Die Netzvolumina
stimmen exakt mit der alten Regel überein, ebenso die Flächen und alle Messwerte. Die Winkel-STLs unterscheiden sich in den Bytes wegen der
Reihenfolge von Knoten und Dreiecken; die Knotenzahl und Dreieckszahl sind gleich, und der größte Abstand der Knoten zur jeweils anderen Oberfläche
ist in beiden Richtungen **0,0 mm**. Die alte Regel hat in diesen Fällen also denselben funktionstragenden Körper getroffen, ohne dass die neue Regel
die Geometrie ändert.

Durchsicht: *Gemessen:* beide neuen Regelfälle und alle vier bestehenden Netze. *Offen:* Verhalten an weiteren Bauteilen und eine eventuelle spätere
Produktintegration. Die Regel ist bewusst nicht in den Produktcode gewandert. Keine neue Abhängigkeit, kein Commit. Ruff und Formatierung sauber.
Vollständige Suite: **2.586 bestanden, 1 übersprungen** in 499 s; der übersprungene Test benötigt pypardiso in `so`.

## Lasteinleitung gegen den Überhangfilter geschützt (Messung, 07.11.2026)

Anlass: Die Behandlung aus „Entartete Aufgabe: Überhangfilter gegen Lasteinleitung“ (04.11.2026) war zunächst nur eine Vorabwarnung. Der Nutzer hat am
06.11.2026 den Schutz freigegeben (Commit 9ec4ab9): `Ueberhangfilter(lastschutz=...)`, `lastschutz_der_aufgabe` und `baue_entwurfskette` in
`optimize/lauf.py`. Für die aktiven Elemente an mindestens einem Lastknoten gilt am Stufenausgang ξ = ρ_ein statt des Überhangabzugs; ihre Ableitung nach der
Eingangsdichte ist am Ausgang 1, der Weg über die Stützung der Schichten darüber bleibt unverändert. Die Elemente darüber werden weiter gefiltert und sehen die
gefilterte Dichte der geschützten als Stütze. Offen war, ob das die Entartung beseitigt. Produktcode, Tests und Konzept bleiben in dieser Messung unverändert.

**Messaufbau.** Unter `spikes/` gibt es kein Skript, das das Volldesign bei anderer Voxelkante rechnet; die Messung vom 04.11.2026 und die Tabelle in „S3: Vorbefund“
stammen aus Wegwerf-Skripten (`energie.py`, `eignung_h.py`), die nicht im Repo liegen. Daher ein einmaliges Skript im Scratchpad (nicht im Repo):
`C:\Users\<user>\AppData\Local\Temp\claude\693c3669d64484e7\a75bae91-453a-4325-ad68-e98a3c337efc\scratchpad\lastschutz_messung.py` (Hilfsrechnung zur Begrenzung der Dichte: `kappe.py`
im selben Ordner). Es benutzt nur Produktfunktionen und baut die Aufgabe wie `spikes/mindestgroesse_abgleich.py::baue_aufbau`: `examples\.lauf_claude.yaml` (Beispielbauteil,
Voxelkante ersetzt durch `dataclasses.replace(_lies(...), voxelgroesse_mm=h)`, dann `baue_aufgabe(..., bettflaeche=None)`). Kette mit Schutz = `baue_entwurfskette(aufgabe,
beta_start=1.0)`; Kette ohne Schutz = dieselben vier Stufen mit `Ueberhangfilter` ohne `lastschutz`. Volldesign x = 1 auf allen aktiven Elementen, β = 1, p = 3, E_min = 1e-9;
Nachgiebigkeit mit `nachgiebigkeit_und_ableitung` (`FEOperator`, Löser „automatisch“), Elementenergie als `s_e · elementenergie(u)`. Interpreter `so`, ein Lauf je Punkt, nacheinander.

### Ergebnis

c = Nachgiebigkeit des Volldesigns in N·mm, Kette wie im Produkt (Dichten bis 1,0047; der Überschwinger des Überhangfilters bleibt stehen). „c gekappt“ ist dieselbe
Dichte auf 1 begrenzt (nur Vergleichswert, nicht die Produktkette). Lastknoten gesamt: Knoten mit Kraftkomponente ≠ 0. „Ohne tragendes Material“ =
`lastknoten_ohne_tragendes_material` (Schwelle 0,1). Energieanteil = Summe der 50 energiereichsten Elemente / Gesamtenergie.

| h | Gitter | aktive Elemente | geschützte Elemente | c mit Schutz | c gekappt (mit Schutz) | c ohne Schutz | Lastknoten gesamt | ohne tragendes Material mit / ohne Schutz | kleinste Nachbardichte der Lastknoten mit / ohne | Energieanteil 50 Elemente mit / ohne | Zeit je Punkt mit / ohne, s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,5 mm | 103 × 19 × 52 | 81.664 | 956 | **5,2043** | 5,2752 | **2.732,235** | 846 | **0 / 34** | 1,0 / 0,004975 | 0,0133 / 0,9748 | 8,2 / 7,6 |
| 1,75 mm | 89 × 17 × 45 | 49.588 | 714 | **5,3731** | 5,4454 | **3.550,046** | 670 | **0 / 30** | 1,0 / 0,004975 | 0,0192 / 0,9756 | 5,5 / 5,4 |
| 1,6 mm | 97 × 18 × 49 | 67.787 | 959 | 5,0724 | 5,1413 | 5,0719 | 828 | 0 / 0 | 1,0 / 1,0009 | 0,0161 / 0,0161 | 6,9 / 6,4 |
| 2,0 mm | 78 × 15 × 40 | 31.764 | 600 | 5,4518 | 5,5245 | 5,4509 | 567 | 0 / 0 | 1,0 / 1,0009 | 0,0243 / 0,0243 | 3,9 / 3,6 |

Die Zeit je Punkt ist Entwurfskette + Lösung + zweite Faktorisierung und Lösung für die Elementenergie (Wanduhr, ein Lauf). Davon die Entwurfskette allein: 0,28 s
(mit) gegen 0,27 s (ohne) bei 1,5 mm, 0,15 s gegen 0,15 s bei 1,75 mm. Aufgabenbau (`baue_aufgabe`): 2,1 s (1,5 mm, erster Punkt), 0,5 s, 0,6 s, 0,4 s. Gesamtlauf aller vier
Punkte 73 s. Der Zeitunterschied zwischen mit und ohne Schutz liegt im Rauschen einer Einzelmessung; ein Zeitgewinn oder -verlust durch den Schutz ist nicht belegt.

### Befund

1. **Die Entartung ist verschwunden.** Mit Schutz liegt c des Volldesigns bei 1,5 mm bei 5,2043 und bei 1,75 mm bei 5,3731, statt 2.732,235 und 3.550,046 ohne Schutz.
   Die Werte ohne Schutz stimmen mit der Messung vom 04.11.2026 (2.732,235; 34 Lastknoten, 0,004975) und mit der Tabelle in „S3“ (3.550) überein; der Messaufbau
   reproduziert also den damaligen. Mit Schutz hängen alle 846 (1,5 mm) bzw. 670 (1,75 mm) Lastknoten an einem Element der Dichte ≥ 1,0.
2. **Keine weiche Stelle im Volldesign.** Mit Schutz ist die kleinste Dichte aller aktiven Elemente bei jeder Voxelkante 1,0. Das energiereichste Element trägt
   0,035 % der Gesamtenergie (1,5 mm), die 50 größten zusammen 1,3 % bis 2,4 % (vorher 97,5 %, einzelnes Element 7,2 %). Die zehn energiereichsten Elemente sind mit Schutz
   ungeschützte Elemente mit Dichte 1,0046 bis 1,0047 an den Lagerbohrungen (x ≈ 14 bis 17 mm), nicht an der Lastzone. Ohne Schutz sind es bei 1,5 und 1,75 mm
   ausschließlich geschützte (Lastknoten-)Elemente mit Dichte 0,00498 an der Oberkante der Lastbohrung (z ≈ 68 bis 69 mm).
3. **Wirkung auf die nicht entarteten Punkte ist klein.** Bei 1,6 und 2,0 mm weicht c mit Schutz um +0,011 % bzw. +0,016 % von c ohne Schutz ab (5,0724 gegen 5,0719;
   5,4518 gegen 5,4509).
4. **Zur Erwartung „rund 5,3 bis 5,5“.** Die frühere Tabelle („S3“: 5,52 / 5,14 / 5,40 bei 2,0 / 1,6 / 1,4 mm) stammt von einer auf 1 begrenzten Dichte (gemessen: gekappt
   ergibt 2,0 mm 5,5245 und 1,6 mm 5,1413). Die Produktkette ohne Begrenzung liefert wegen des Überschwingers des Überhangfilters (bis 0,5 % in der Dichte, rund 1,5 % in der
   Steifigkeit, siehe `fem/operator.py::DICHTE_SPIELRAUM`) rund 1,3 % weniger. Bei 1,5 mm mit Schutz und Begrenzung ergibt sich 5,2752, **genau** der Wert ohne Überhangfilter vom
   04.11.2026; bei 1,75 mm 5,4454. Zwischen den Voxelkanten schwankt c von 5,07 bis 5,45 (ungekappt) bzw. 5,14 bis 5,52 (gekappt), was an der Gitterlage der Geometrie liegt;
   1,6 mm unterschreitet die Spanne 5,3 bis 5,5 leicht, ohne Entartungsmerkmal (Energie gleichmäßig, kleinste Dichte 1,0).
5. **Lage der geschützten Elemente (Diagnose).** Bei 1,5 mm sind 956 aktive Elemente geschützt (z-Zeilen 34 bis 47, die Lastbohrung um z = 60 mm). 170 davon haben unmittelbar
   darunter ein Element mit Dichte < 0,1 (obere Hälfte der Bohrung, die Unterseite ist freier Hohlraum) und ebenso 170 darüber (untere Hälfte). Bei 1,75 mm sind es je 112, bei
   1,6 mm 145, bei 2,0 mm 84. Im Volldesign hat jedes aktive Element die Dichte ≥ 1,0; über einem geschützten Element liegt keine weiche Schicht. Ob ein geschütztes Element über dem
   Hohlraum **im Druck** freischwebend steht, ist damit nicht gemessen (siehe Grenzen).

### Grenzen

- **Nur das Volldesign (x = 1) wurde gerechnet**, kein Optimierungslauf. Gemessen ist: Die Kette trennt die Lasteinleitung bei x = 1 nicht mehr ab. Ein Lauf bei 1,5 oder 1,75 mm mit
  Schutz (früher c Kette 2735 mit Sprüngen bei jeder p-Stufung) wurde **nicht** wiederholt. **[A]:** Der Schutz beseitigt die Entartung auch im Lauf; im Entwurf bleibt die
  Eingangsdichte der geschützten Elemente Sache des Optimierers (ξ = ρ_ein, kein Erzwingen von 1).
- **Andere Bauteile [A].** Gemessen ist ein Bauteil mit einer Lastzone (Zylinder r = 7,5 mm) und vier Voxelkanten. Für Lasten auf freien Oberflächen, Momente, mehrere Lastfälle
  oder andere Gitterlagen ist nichts gemessen. Dass „Elemente an Lastknoten“ als Schutzumfang genügt (statt zum Beispiel eine Lage mehr), ist an diesem Bauteil gezeigt, nicht allgemein.
- **Druckbarkeit freischwebender geschützter Elemente nicht untersucht.** Der Schutz nimmt die Elemente an den Lastknoten aus dem Überhangabzug aus. Wo ein geschütztes Element über
  einem Hohlraum steht (170 bei 1,5 mm), hat der Filter keinen Überhang mehr entfernt; ob im Druck ein unzulässiger Überhang entsteht, hat weder diese Messung noch die Netzprüfung geklärt.
  Das Konzept nennt Überhänge geschützter Zonen selbst als Sache der Prüfung am Netz und Löcher quer zur Druckrichtung als offenen Punkt. Eine Alternative (geschützte Elemente im
  Schichtdurchlauf wie feste behandeln, also gedruckt und stützend) wurde nicht gerechnet und braucht eine Rückfrage des Nutzers.
- **Frühere Spike-Zahlen sind mit Schutz nicht mehr bitgleich.** Zahlen aus Läufen und Messungen vor Commit 9ec4ab9, die über `baue_entwurfskette` liefen, sind mit der alten Kette
  entstanden. Bei nicht entarteten Voxelkanten ist der Unterschied klein (c des Volldesigns +0,011 % bis +0,016 % bei 1,6 und 2,0 mm), aber nicht null; Vergleiche gegen alte Zahlen brauchen
  für sie eine neue Messung. Betroffen sind insbesondere die Hybridläufe und Abgleiche des Mindestgrößen-Blocks bei 1 mm, die hier **nicht** neu gerechnet wurden.
- Rechenzeit: je ein Lauf, nur Wanduhrzeit; Streuung nicht bestimmt.

### Vorschlag für `docs/konzept.md` (vom Nutzer am 07.11.2026 freigegeben und im Konzept, Abschnitt Überhangfilter, eingetragen)

Im Abschnitt zum Überhangfilter steht: „…leere als nicht stützend (ξ = 0); gefiltert werden nur aktive Elemente.“ Vorschlag zur Ergänzung: „Gefiltert werden nur aktive Elemente.
**Ausgenommen sind die aktiven Elemente, die an einem Lastknoten irgendeines Lastfalls hängen** (Lastknoten: Knoten mit einer Kraftkomponente ≠ 0): Für sie gilt am Stufenausgang
ξ = ρ̃ statt des Überhangabzugs, die Ableitung nach der Eingangsdichte ist dort 1. Die Elemente darüber werden wie bisher gefiltert und sehen die gefilterte Dichte der geschützten als
Stütze.“ Begründung: Bei 1,5 und 1,75 mm setzt der Überhangfilter die unterste Zeile über dem Hohlraum neben den Lastknoten auf den Filterrest 0,004975 und trennt die Last vom
tragenden Material (c des Volldesigns 2.732 bzw. 3.550 statt rund 5,3; Messungen vom 04.11. und 07.11.2026). Die Prüfung `lastknoten_ohne_tragendes_material` bleibt als Sicherung für
Lastknoten, die an keinem aktiven oder festen Element hängen. Ob der Schutz auf die Elemente an den Lastknoten beschränkt bleibt oder eine Lage mehr umfasst, ist nicht entschieden.

### Durchsicht

1. **Analyse.** *Gemessen:* c des Volldesigns, Lastknoten ohne tragendes Material, kleinste Nachbardichte, Energieanteil der 50 größten Elemente und Zeit je Punkt bei 1,5 / 1,75 / 1,6 / 2,0 mm, jeweils
   mit und ohne Schutz; die Reproduktion der Messung vom 04.11.2026 (2.732,235 und 3.550); die Erklärung der Differenz zur früheren Tabelle (Dichte auf 1 begrenzt: 5,2752 bei 1,5 mm, 5,5245 bei
   2,0 mm, 5,1413 bei 1,6 mm). *[A], bleibt offen:* Wirkung im Optimierungslauf; andere Bauteile, Lasten, Lastfälle; Druckbarkeit freischwebender geschützter Elemente; ob eine Lage mehr oder die
   Behandlung als feste Elemente besser wäre. *Gilt nicht mehr unbesehen:* (a) „Anteil der größten 50 Elemente 0,975 / 0,976“ und „c des Volldesigns 2.732 / 3.550“ im Abschnitt „S3: Vorbefund“
   beschreiben die Kette **vor** dem Schutz; (b) „keine automatische Änderung“ im Abschnitt „Entartete Aufgabe“ ist durch den Schutz überholt, die Prüfung bleibt als Sicherung; (c) Zahlen von Läufen
   vor 9ec4ab9 sind mit der jetzigen Kette nicht bitgleich. Die alten Abschnitte sind unverändert; dieser Abschnitt ist der Verweis.
2. **Aufräumen.** Das Messskript steht im Scratchpad und wird nicht ins Repo übernommen; es hat seine Frage beantwortet und hätte als Spike nur Rechenzeit gekostet. Die Herleitung der Lastknoten-Elemente
   steht an einer Stelle (`lastschutz_der_aufgabe` über `lasteinleitungszone`). Die Wegwerf-Skripte `energie.py` und `eignung_h.py` des S3-Blocks sind nicht im Repo; die Messung ist jetzt über dieses
   Skript nachvollziehbar, nicht über einen Spike. Keine Änderung an `src/` oder `tests/`.
3. **Optimierung.** Keine. Der Schutz kostet keine messbare Zeit (Entwurfskette 0,28 s gegen 0,27 s bei 1,5 mm); ohne Vorher-Nachher-Zahl wäre eine Optimierung nicht begründet.
4. **Richtigkeit.** `python -m pytest tests/test_lastschutz.py tests/test_optimize.py -q`: **48 bestanden**; `ruff check src tests`: sauber; `ruff format --check src tests spikes`: sauber (309 Dateien). Vollständige
   Suite (vom Auftraggeber gemeldet, hier nicht erneut gelaufen): 2.639 bestanden, 1 übersprungen. Durchsicht gegen das Konzept: Der Schutz weicht von „gefiltert werden nur aktive Elemente“ ab (Ausnahme für Elemente an
   Lastknoten); die Abweichung steht oben als Vorschlag, `docs/konzept.md` ist nicht geändert. Die Werte ohne Schutz stimmen mit der früheren Messung überein; damit ist der Messaufbau nachgeprüft.

## Mindestgröße: Hybridläufe v0 dann b1n bei 1 mm, neu mit Lastschutz (Messung, 07.11.2026)

Anlass: Die Hybridläufe vom 04.11.2026 liefen mit der Kette **vor** dem Schutz der Lasteinleitung (Commit 9ec4ab9, siehe „Entartete Aufgabe“ und „Lasteinleitung geschützt“); der
Abschnitt dort nennt sie als nicht mehr bitgleich. Frage des Nutzers (07.11.2026): erst neu messen, dann den Umschaltpunkt x für den Einbau von b1n festlegen. Entscheidungsregel
unverändert von 04.11.: Wirkt b1n bei x = 10 und 25 wie bei 50 (Netz < 3 mm unter 0,2 %), ist die Wirkung keine Funktion der Reife; wirkt es erst bei 50, liegt ein Schwellwert zwischen
25 und 50; dazwischen ist es eine Funktion von x.

Spike `spikes/mindestgroesse_abgleich.py` **unverändert**, Aufrufe wie am 04.11. (Skript `hybrid_neu.ps1` im Scratchpad), **eine** Abweichung: Der Lauf x = 50 verwendet jetzt wie die
anderen Fortsetzungen `--festigkeit aus` (04.11.: `ero`). Beispielbauteil `examples\.lauf_claude.yaml`, 1 mm, 270.525 aktive Elemente, Interpreter `so`. Acht Läufe nacheinander als
Hintergrundjob (00:24 bis 06:31, 6,1 h), kein fremder Rechenlauf; alle Rückgabewerte 0, Rückfälle 0, Speicherwache nie ausgelöst (Spitze Arbeitssatz Kind 8,0 GB, System 16,5 GB).
Alle Zahlen stammen aus `abgleich.jsonl` je Lauf (Scratchpad-Skripte `hybrid_neu_auswerten.py`, `hybrid_neu_detail.py`); nichts geschätzt. Vorläufe liefen mit Schwelle 0,5, die
Endbewertung der Fortsetzungen mit der Bisektionsschwelle.

### Ergebnis: Endwerte (Iteration 150, mittlerer Entwurf, β = 16); in Klammern der Wert vom 04.11. (alte Kette)

| | v0 | x = 0 (Vollauf) | **x = 10** | **x = 25** | **x = 50** |
|---|---:|---:|---:|---:|---:|
| Netz < 3 mm | 0,742 % (0,717) | 1,121 % (1,236) | **0,953 %** (1,117) | **0,639 %** (0,517) | **0,129 %** (0,0605, ero) |
| Stellen | 382 (365) | 500 (500) | **384** (396) | **348** (358) | **86** (43, ero) |
| Brücken | 1 | 0 | 0 | 0 | 0 |
| Voxel ξ < 3 mm | 0,800 % | 0,628 % | 0,527 % | 0,439 % | 0,170 % |
| dünne Voxel | 1.292 (1.251) | 1.020 (1.117) | **845** (869) | **741** (631) | **324** (202, ero) |
| c Kette | 8,801 | 9,167 | 8,860 | 9,503 | 9,384 |
| c binär | 8,745 | 9,161 (+4,76 %) | 8,836 (+1,03 %) | 9,492 (+8,54 %) | 9,365 (+7,09 %) |
| V ξ | 0,49995 | 0,50011 | 0,50013 | 0,50002 | 0,50013 |
| V_dil exakt / ohne | – | 0,5695 / 0,5679 | 0,5757 / 0,5738 | 0,5639 / 0,5636 | 0,5671 / 0,5672 |
| Abweichung ohne gegen exakt | – | −0,27 % | −0,33 % | −0,05 % | +0,02 % |
| Grau ξ | 3,69 % | 2,21 % | 2,45 % | 1,97 % | 2,05 % |
| Schwelle (Netz) | 0,4771 | 0,4807 | 0,4828 | 0,4772 | 0,4795 |
| Wandzeit Fortsetzung | 3.304 s | 4.133 s | 3.520 s | 3.560 s | 2.619 s |
| Median s je Iteration | 27,7 | 21,8 | 21,7 | 24,3 | 23,4 |

Relativ zu v0: Netzfläche x = 0 +51 %, x = 10 +28 %, x = 25 −14 %, x = 50 **−83 %**; Stellen +31 %, +0,5 %, −9 %, **−77 %**; dünne Voxel −21 %, −35 %, −43 %, **−75 %**. Alle drei Maße
ändern sich über x = 0, 10, 25, 50 **monoton**, so wie am 04.11. Die Schwelle der Netzerzeugung liegt bei allen Läufen zwischen 0,477 und 0,483 (am 04.11. 0,5000 bei x = 0 und 10, daher
sind die Netzzahlen von damals und jetzt bei diesen beiden nicht gleich zu lesen).

**Entscheidungsregel angewendet:** Bei x = 10 und 25 liegt das Netzmaß mit 0,953 % und 0,639 % **weit über** 0,2 %; nur x = 50 (0,129 %) liegt darunter. Damit gilt der zweite Fall
(Wirkung erst bei später Umschaltung), mit einem Schwellwert **zwischen 25 und 50**, der nicht lokalisiert ist (kein Punkt dazwischen gerechnet). Die Zahl der Stellen sinkt bei x ≤ 25
kaum (500 → 348), bei 50 deutlich (86).

### Vergleich mit den Zahlen vom 04.11.

- Die Rangfolge und der Gang über x sind **erhalten**; die Beträge liegen bei x = 0, 10 und 25 innerhalb von etwa ±20 %, bei x = 50 aber **höher**: 0,129 % / 86 / 324 gegen 0,0605 % / 43 / 202.
  Der Lauf mit `ero` (siehe „Nachlauf x = 50 mit ero“ unten) liefert 0,123 % / 87 / 265, also praktisch dasselbe wie `aus`: Die Festigkeitsbehandlung erklärt den Unterschied **nicht**.
- Vorlauf-Kontrolle: Der Vorlauf bis 50 liefert c = 10,62 in der letzten Iteration; die Vorläufe 10 und 25 enden bei 8,20 und 11,35. Bitgleichheit gegen die 04.11.-Vorläufe wird nicht
  erwartet und wurde nicht geprüft (die Kette hat sich geändert).
- Dünne Voxel bei der Umschaltung (Schwelle 0,5): x = 10 **246**, x = 25 **606**, x = 50 **1.153** (04.11.: 255 / 653 / 1.119). Grau ξ bei der Umschaltung 74,8 % / 59,1 % / 27,8 %.

### Ausschläge von c: hier hat der Lastschutz viel verändert

| Anlass | x = 0 | x = 10 | x = 25 | x = 50 |
|---|---|---|---|---|
| erste b1n-Iteration, c gegen letzte v0-Iteration | – | 11,70 (×1,43; 04.11. ×1,4) | **32,0** (×2,8; 04.11. ×4,3) | **42,1** (×3,97; 04.11. **×184**, 1.954) |
| CG Zustand in der ersten Iteration | – | 9 | 19 | 43 |
| β 1 → 2 (It. 25/26) | 23,98 (×1,36; 04.11. 25,80) | 24,22 (×1,44; 04.11. 24,85) | – | – |
| β 2 → 4 (It. 50) | **20,5** (×1,81; 04.11. **674,96**) | **21,2** (×1,89; 04.11. **423,10**) | 18,8 (×1,61; 04.11. 75,65) | (fällt mit der Umschaltung zusammen) |
| erste Stauchung von V*_dil | ohne Ausschlag | It. 20 ohne Ausschlag | It. 35: V* 0,6539 → 0,5413; c 9,96 → **33,4** bei It. 37 (×3,4; 04.11. ×3,1), V_int bis 0,4395 | It. 60: V* 0,6541 → 0,5541; c 9,36 → **460,9** bei It. 63 (×49; 04.11. 183,9, ×19), V_int bis 0,4400 |
| β 4 → 8 (It. 75) | 15,18 | 12,39 | 12,87 | 11,51 |
| β 8 → 16 (It. 100) | 11,04 | 10,80 | 11,33 | 11,11 |
| größtes c / Iterationen mit c > 20 | 23,98 bei It. 26; It. 26, 50 | 24,22 bei It. 26; It. 26, 50 | 33,4 bei It. 37; It. 25, 37, 38, 51, 52 | **460,9 bei It. 63**; It. 50, 63, 64 |

Gemessen: (1) Der Sprung bei der Umschaltung bei x = 50 ist von ×184 auf ×4 gefallen, die β-Sprünge bei It. 50 von ×60 / ×38 / ×6,4 auf ×1,8 / ×1,9 / ×1,6. Das stützt, dass die
abgetrennte Lasteinleitung die Ausschläge der 04.11.-Läufe **mitverursacht** hat (nicht bewiesen, dass sie die einzige Ursache war; ohne Schutz wurde nichts neu gerechnet). (2) Der Ausschlag bei der
**Stauchung** der Anfangsschranke ist dagegen **nicht** verschwunden und bei x = 50 größer geworden (×49 gegen ×19). Er hängt am Stauchen von V*_dil von 0,654 auf 0,554 (V_int fällt dabei von 0,59 auf 0,44),
also an der Schranke, nicht an der Lasteinleitung. Bei x = 0 und 10, deren Schranke nur von 0,55 auf 0,53 geht, gibt es ihn nicht. **[A]:** Die Größe des Ausschlags wächst mit dem Betrag der
Stauchung (0,654 → 0,541 bei x = 25, 0,654 → 0,554 bei x = 50); die Kleinheit der Stichprobe (zwei Läufe) lässt keine Gesetzmäßigkeit zu.

### Verlauf der dünnen Voxel (Voxelöffnung 3 mm, Schwelle 0,5, ohne Netz; Zwischenstände)

| Lauf | Umschaltung | +24/25 | +49/50 | +74/75 | +99/100 | +124/125 | Ende (150) |
|---|---:|---:|---:|---:|---:|---:|---:|
| x = 0 (It. 24 / 49 / 74 / 99 / 124) | – | 3.151 | 1.579 | 1.391 | 1.178 | 1.129 | 1.020 |
| x = 10 (It. 34 / 59 / 84 / 109 / 134) | 246 | 1.526 | 1.286 | 980 | 924 | 877 | 845 |
| x = 25 (It. 49 / 74 / 99 / 124) | 606 | 1.066 | 907 | 956 | 832 | – | 741 |
| x = 50 (It. 74 / 99 / 124) | 1.153 | **287** | 281 | 344 | – | – | 324 |
| v0 (It. 74 / 99 / 124 / 150) | 1.153 | 963 | 1.155 | 1.307 | – | – | 1.292 |

(Spaltenüberschrift „+24/25“ = Zwischenstände nach 25 Iterationen der Fortsetzung, absolute Iteration in der Zeilenbeschriftung.) Die Zahl der dünnen Voxel **steigt unmittelbar nach der
Umschaltung** bei x = 10 (246 → 1.526) und x = 25 (606 → 1.066), während sie bei x = 50 von 1.153 auf 287 fällt, wie am 04.11. (255 → 1.481, 653 → 1.213, 1.119 → 175). Bei x = 50 wird also
abgebaut, bei x ≤ 25 entstehen neue dünne Stellen, weil der Entwurf zur Umschaltung noch nicht ausgebildet ist; b1n beseitigt sie danach nur teilweise. Von +74 bis zum Ende steigt die Zahl bei
x = 50 wieder leicht (287 → 324).

### Nachlauf x = 50 mit ero (Messung, 07.11.2026)

Frage: Erklärt `ero` statt `aus` den Unterschied zum Lauf vom 04.11.? Aufruf wie `b50`, nur `--festigkeit ero`, Start `v50\checkpoint.npz` (derselbe Vorlauf), 100 Iterationen, 12:02 bis 12:56 (3.097 s), Rückgabe 0, keine Rückfälle.

| | x = 50, aus | x = 50, **ero** | 04.11. (ero, alte Kette) |
|---|---:|---:|---:|
| Netz < 3 mm | 0,129 % | **0,123 %** | 0,0605 % |
| Stellen | 86 | **87** | 43 |
| dünne Voxel | 324 | **265** | 202 |
| Voxel ξ < 3 mm | 0,170 % | 0,142 % | 0,102 % |
| c Kette / c binär | 9,384 / 9,365 | 9,342 / 9,341 | 9,269 / 9,267 |
| V_dil exakt / ohne | 0,5671 / 0,5672 | 0,5678 / 0,5674 | 0,5679 / 0,5677 |
| Median s je Iteration | 23,4 | 26,4 | – |
| größtes c (Iteration) | 460,9 (63) | 325,4 (63) | 183,9 (63) |

Gemessen: `ero` und `aus` liefern bei x = 50 dieselben dünnen Stellen (123 gegen 129 in der Netzfläche, 87 gegen 86 Stellen); die Festigkeitsbedingung am erodierten Entwurf kostet 3 s je Iteration und ändert die Wirkung von b1n auf die dünnen Stellen nicht. Der erste Wert nach der Umschaltung (c = 42,14) ist bitgleich, wie zu erwarten (gleicher Start, Festigkeit erst danach wirksam). Der Unterschied zum 04.11. (Faktor 2 in Netz und Stellen) bleibt, und der Ausschlag bei It. 63 ist auch mit `ero` größer als damals (325 gegen 184). Beide gehen auf die geänderte Kette (Lastschutz) oder auf die Streuung zurück; **[A]**, nicht getrennt. Folge für die Festlegung von x: Die Wirkung bei x = 50 ist mit 0,12 bis 0,13 % gegen 0,74 % bei v0 gesichert, der genaue Betrag ist es nur auf etwa einen Faktor 2.

### Grenzen

- **Ein Lauf je Konfiguration, keine Streuung gemessen.** Unterschiede von rund 10 bis 20 % in einzelnen Maßen (zum Beispiel x = 0: 500 gegen 500 Stellen, aber 1,236 % gegen 1,121 %) liegen in der Größe dessen, was die
  Schwelle der Netzerzeugung und die Kette ändern; bewertet wird deshalb der Gang über x, nicht einzelne Beträge.
- **Der Lauf x = 50 liegt höher als der vom 04.11.** (0,129 % / 86 / 324 gegen 0,0605 % / 43 / 202), und zwar nicht wegen ero/aus (Nachlauf: 0,123 % / 87 / 265). **[A]:** Ursache ist die Kette mit Lastschutz (auch der Vorlauf bis 50 lief mit ihr) oder die Streuung zwischen Läufen; nicht getrennt, weil dafür ein Lauf mit der alten Kette nötig wäre.
- **Nur ein Bauteil, ein Lastfall [A].** Dass der Schwellwert bei 1 mm zwischen 25 und 50 liegt, gilt für dieses Bauteil; am Winkelbeispiel oder anderen Rastern ist nichts gemessen.
  Auch die Reife (Grau ξ, dünne Voxel zur Umschaltung) ist bauteilabhängig; x als Iterationszahl ist ein Ersatz für ein Reifemaß, kein Maß.
- **Druckbarkeit und Festigkeit nicht bewertet.** Die Kennzahlen sind Geometrie (dünne Stellen) und Steifigkeit (c); Festigkeit läuft in der Fortsetzung bewusst aus.
- Wandzeiten: je ein Lauf, nur Wanduhrzeit; v0 braucht mit Festigkeit `mittel` 27,7 s je Iteration, b1n ohne Festigkeit 21,7 bis 24,3 s. Das ist kein Vergleich der Variante allein.

### Folgerung (zur Entscheidung durch den Nutzer; nichts eingebaut)

- Die Wirkung von b1n auf die dünnen Stellen ist eine Funktion des Umschaltzeitpunkts mit einem Schwellwert zwischen x = 25 und x = 50. Bei x ≤ 25 wirkt b1n nicht ausreichend
  (Netz 0,64 bis 1,12 % gegen 0,74 % bei v0), bei x = 50 ja (0,129 %).
- Der Preis des späten Umschaltens ist der Anstieg von c binär gegenüber v0 (+7,1 % bei x = 50, +8,5 % bei x = 25, +1,0 % bei x = 10) und der Ausschlag bei der Stauchung der Anfangsschranke
  (bis ×49 bei x = 50). Der Ausschlag bei der Umschaltung selbst ist durch den Schutz klein geworden (×4 statt ×184), Rückfälle gab es keine.
- Offen für die Festlegung: (a) x = 50 oder ein Wert dazwischen (35 bis 45; je ein Lauf ca. 1,2 h Fortsetzung plus Vorlauf); (b) ob die Umschaltung an eine Reifegröße (Grau ξ unter 30 %) statt an eine feste
  Iterationszahl gebunden wird; (c) ob die Schranke bei der Umschaltung anders als bei Gl. 13 gestaucht wird, um den Ausschlag bei der Stauchung zu verringern. Alle drei sind Entscheidungen, keine Messungen.

### Durchsicht

1. **Analyse.** *Gemessen:* Alle Zahlen oben stammen aus acht Läufen mit der Kette samt Lastschutz; die Abnahme der Ausschläge bei der Umschaltung und den β-Wechseln gegenüber dem 04.11.
   (Zeile „Ausschläge“). *[A], bleibt offen:* Streuung; Ursache der höheren Werte bei x = 50 (Lastschutz oder Streuung; ero/aus ist ausgeschlossen); Lage des Schwellwerts zwischen 25 und 50; Übertragbarkeit auf andere
   Bauteile und Raster; ein Lauf ohne Lastschutz mit der neuen Auswertung wurde nicht gerechnet. *Gilt nicht mehr unbesehen:* Die Tabellen und Ausschlagszahlen im Abschnitt vom 04.11.2026 (und die Abgleiche davor,
   etwa „Anfangsschranke bei 1 mm und Vollauf bei 1,5 mm“, „1-mm-Vollauf b1n ohne Festigkeit“) beschreiben die Kette **vor** dem Schutz; für Betragsvergleiche gilt dieser Abschnitt, für die Rangfolge beide.
   Die Aussage dort, der Ausschlag bei der Umschaltung sei ein Problem der späten Umschaltung (×184), ist mit der neuen Kette nicht mehr richtig (×4).
2. **Aufräumen.** Keine Änderung an `src/`, `tests/` oder `spikes/`. Die Scratchpad-Skripte (`hybrid_neu.ps1`, `hybrid_neu_auswerten.py`, `hybrid_neu_detail.py`) haben ihre Frage beantwortet und
   kommen nicht ins Repo. Der Spike `mindestgroesse_abgleich.py` bleibt, weil der Einbau von b1n und die Festlegung von x noch Läufe brauchen.
3. **Optimierung.** Keine; Zeitgewinne nur gemessen, kein Eingriff, daher keine Vorher-Nachher-Zahl.
4. **Richtigkeit.** Kein Code geändert; die letzte Vollsuite lief vor der Messreihe (2.639 bestanden, 1 übersprungen, `ruff check` und `ruff format --check` sauber). Durchsicht gegen den Auftrag: Die
   Läufe verwenden dieselben Aufrufe wie am 04.11. mit der einen genannten Abweichung (aus statt ero bei x = 50); Mess- und Auswerteskripte lesen nur `abgleich.jsonl`. Die Entscheidungsregel wurde vor der
   Auswertung dem Abschnitt vom 04.11. entnommen, nicht angepasst.

## Mindestgröße: b1n im Produkt, Produktlauf bei 1 mm und Durchsicht (07.11.2026)

Eingebaut in Commit 574dde2 (Tests zuerst, 66 neue Tests in `tests/test_mindestgroesse_b1n.py`, neues Modul `optimize/robust.py`); Konzept: Abschnitt „Mindestgröße“, Commit 47d30f1. Umschaltung: ab p ≥ 3 und β ≥ 4, sobald der Grauanteil der **vorigen** Iteration höchstens 0,30 beträgt [A: Schwelle stützt sich auf einen Messpunkt; „ab dieser Stufe in jeder Iteration“, nicht nur an Stufenwechseln].

### Produktlauf (`rechne`, Beispielbauteil, 1 mm, 270.525 aktive Elemente, 150 Iterationen, 71,4 min, ca. 25 s je Iteration)

| | Produkt | Hybrid `b50` (aus) | Hybrid `b50_ero` |
|---|---:|---:|---:|
| Umschaltung | Iteration 50, Grauanteil davor 0,283 | 50 | 50 |
| c der ersten b1n-Iteration | 42,14 | 42,14 | 42,14 |
| V\*\_dil bei Umschaltung / nach dem Stauchen | 0,6548 / 0,5541 | 0,6548 / 0,5541 | – |
| größter Ausschlag von c | 325,4 (It. 63) | 460,9 | 325,4 |
| Netz < 3 mm (am `ergebnis.stl`, 69.350 Dreiecke) | **0,126 %** | 0,129 % | 0,123 % |
| Stellen / Brücken | 86 / 0 | 86 / 0 | 87 / 0 |

Ende: c = 11,04, Grauanteil 2,04 %, keine Rückfälle, V\_dil 0,5674 ohne und 0,5678 mit Überhangfilter (−0,06 %). Das Produkt reproduziert damit die Hybridmessung (Netzmaß von `ergebnis.stl` mit `finde_duenne_stellen` und `pruefe_bruecken`, wie im Spike). Gemessen ist ein Lauf; Streuung nicht bestimmt.

### Befund: der Nachweis am fertigen Netz scheitert bei 1 mm am Speicher (nicht durch b1n)

Der Produktlauf brach nach Netz, Festigkeitsprüfung und Vergröberung auf 22.438 Dreiecke im Nachweis ab („Out of memory during gssv“), es entstanden weder Bericht noch Nachweis. Getrennte Messung (Skript im Scratchpad, Speicherwache 21 GB System von 24 GB): Der Nachweis **allein** auf `ergebnis.stl` reißt die Grenze nach 924 s (Start 5,75 GB belegt); derselbe Nachweis mit dem Quellstand **vor** 3e2bd01 (Haut ohne Entfernung degenerierter Dreiecke) nach 1.063 s (Start 6,44 GB). Beides ist **nicht** b1n und **nicht** die heutige Änderung der Haut. Der Abschnitt zum Nachweis bei 1 mm (um Zeile 2987 und 3057) hatte den Speicher bereits als Problem benannt; die damals getroffene Entkopplung der Netzgröße von der Voxelkante genügt für dieses Bauteil nicht. Ursache im Löser (SuperLU auf quadratischen Tetraedern, `loeser="automatisch"`) ist **vermutet, nicht untersucht** [A]. Offen: Wahl eines iterativen Lösers oder gröberes Nachweisnetz; eine Entscheidung des Nutzers.

### Durchsicht

1. **Analyse.** *Gemessen:* Umschaltpunkt, c-Verlauf, Schranken, Netzmaß im Produkt gegen Hybrid (oben); Nachweis-Speicher. *[A], bleibt offen:* Schwelle 0,30 und Zeitpunkt der Umschaltung bei anderen Bauteilen; Streuung; die Voreinstellung `mindestgroesse_robust=False` in `fuehre_lauf_aus` (an in `rechne_projekt` und Nachrechnung) wegen kurzer Testläufe, deren erodierter Entwurf bei der Umschaltung fast leer ist; Pendelwarnung nach der Umschaltung (Ausschlag beim Stauchen von V\*\_dil); Tetraederpfad, AMG mit `hierarchie_halten` und Mehrgitter oberhalb der Lösergrenze mit b1n nicht geprüft; Festlegungen ohne Konzeptstelle: V\*\_dil wird bei Nachrechnung und Stufenlauf mit neuem Ziel neu nach Gl. 13 gesetzt, „Nachgiebigkeit“ im Ergebnis ist die des gedruckten Entwurfs, G die am erodierten. *Gilt nicht mehr unbesehen:* Zahlen des Produkts vor 574dde2 bei Läufen über 50 Iterationen mit Mindestgröße ≠ b1n (das Produkt rechnet jetzt b1n ab Grauanteil 0,30); der Abschnitt „Mindestgröße“ im Konzept ist nun Beschreibung des Produkts.
2. **Aufräumen.** Die Gl.-13-Herleitung steht im Produkt in `robust.py`, im Spike `mindestgroesse_vorschlag.py` noch einmal: Umstellung der Spikes auf `robust.py` oder Löschen nach Bestandsaufnahme steht aus (Aufräum-Vormerkung). Scratchpad-Skripte kommen nicht ins Repo.
3. **Optimierung.** Keine. Zeit je Iteration im Produktlauf ca. 25 s, in der Größe der Hybridläufe (22 bis 26 s); ohne Vorher-Nachher-Zahl keine Änderung.
4. **Richtigkeit.** `python -m pytest`: 2.705 bestanden, 1 übersprungen; `ruff check` und `ruff format --check` sauber (311 Dateien). Abgleich gegen den Spike auf einer kleinen Aufgabe: bis Iteration 49 bitgleich, danach 6e-12 (Ursache: andere Normierung der Volumenbedingung). Durchsicht von `robust.py` gegen das Konzept durch mich; die Berichtsausgabe von b1n ist wegen des abgebrochenen Nachweises am Beispielbauteil **nicht** gesehen, nur im `rechne`-Test der kleinen Aufgabe.

## Netznachweis: iterativer Löser (CG mit AMG) statt SuperLU (07.11.2026)

Anlass: Der Nachweis am fertigen Netz scheiterte im 1-mm-Produktlauf an SuperLU („Out of memory during gssv", Abschnitt oben). Entscheidung des Nutzers: iterativer Löser. Eingebaut als `loeser="iterativ"` in `validation/tetraeder_fe.py::loese_tetraeder`; `automatisch` nimmt PARDISO, wenn installiert, sonst **iterativ** (bisher SuperLU); `superlu` bleibt ausdrücklich wählbar. Wiederverwendet: `fem.loeser.AmgLoeser` (pyamg smoothed aggregation, Vorgabeparameter, Keim `LOESER_KEIM`, Prüfung des echten Residuums) und `fem.loeser.starrkoerpermoden`; neu nur `tet_starrkoerpermoden` (prüft, dass die Freiheitsgrade je Punkt x, y, z am selben Ort liegen) und `_loese_iterativ` (kondensierte Matrix, Moden auf die freien Freiheitsgrade eingeschränkt, deutscher Fehler ohne Rückfall auf SuperLU).

### Spike (`spikes/tet_amg_nachweis.py`, Bauteil aus `examples`, `ergebnis.stl` des 1-mm-Laufs, Speicherwache 21 GB)

Dof-Zuordnung: Orte der drei Freiheitsgrade je Punkt gleich; |K B| / (|K| |B|) ohne Lager 2e-19 bis 5e-19, in Blockordnung (falsche Zuordnung) 1e-3.

4-mm-Netz (48.084 Tetraeder, 235.113 freie Freiheitsgrade), gegen SuperLU auf derselben Matrix:

| Verfahren | Schritte | Zeit | c relativ | Auslastung relativ | u max relativ | Arbeitssatz in der Phase |
|---|---|---|---|---|---|---|
| AMG 1e-6 | 106 | 21,8 s | 3,0e-12 | 4,2e-9 | 6,6e-8 | 1,2 GB |
| AMG 1e-8 | 136 | 28,3 s | 3,0e-12 | 2,4e-11 | 5,9e-10 | 1,2 GB |
| AMG 1e-10 | 161 | 33,1 s | 3,0e-12 | 3,9e-12 | 6,4e-12 | 1,2 GB |
| SuperLU | -- | 227 s | Bezug | Bezug | Bezug | 7,9 GB |

AMG-Aufbau 4,1 s, Ebenen 235.113 / 5.544 / 108 / 6, Operatorkomplexität 1,07. Ein erster Lauf auf einem anderen fTetWild-Netz (52.119 Tetraeder) gab 122 / 153 / 179 Schritte und SuperLU 289 s, 8,5 GB.

2-mm-Netz, der echte Fall (183.897 Tetraeder, 827.361 freie Freiheitsgrade; ohne SuperLU, Bezug 1e-10): 1e-6 100 Schritte / 85 s, 1e-8 122 / 102 s, 1e-10 147 / 130 s; bei 1e-8 c 8e-14, Auslastung 1,3e-10, u 2,4e-10 relativ. Zusammenbau 79,5 s mit 9,0 GB Arbeitssatz -- **die Speicherspitze liegt im Zusammenbau durch scikit-fem, nicht im Löser** (AMG-Aufbau 17 s, Arbeitssatz in der Phase 4,9 GB, CG 2,5 GB). Prozessspitze 9,7 GB.

Wahl: `ITERATIV_TOLERANZ` = `STANDARD_TOLERANZ` = 1e-8 (dieselbe wie jeder Nachweis im Projekt; gefordert waren etwa 1e-6 relativ gleich, 1e-8 hält zwei bis vier Stellen Abstand), `ITERATIV_MAXIT` = 500 (gut das Dreifache von 136, Muster `DECKEL_FAKTOR`). Beide im Code begründet, im Konzept und im Bericht unter „Interne Konstanten".

### Produkt am echten Fall (`nachweis_allein.py` im Scratchpad, `loeser="automatisch"`, ohne PARDISO)

188.155 Tetraeder, 849.969 Freiheitsgrade, Löser iterativ, 137 Iterationen, Restresiduum 8,9e-9; c = 9,606 N*mm, Auslastung 0,0521; 343 s gesamt (Nachweis 339 s); Spitze Prozess 9,9 GB, Spitze System 18,7 GB (Start 9,2 GB belegt). Kein Vergleich mit dem Voxelmodell in diesem Lauf (Werte nicht übergeben).

### Durchsicht

1. **Analyse.** *Gemessen:* Gleichheit mit SuperLU am 4-mm-Netz, Schritte, Zeit, Speicher an 4- und 2-mm-Netz, Lauf des Produkts am echten Fall. *[A]:* dass 500 Schritte für zierlichere oder schlechter angebundene Bauteile genügen; dass pyamg-Vorgaben für andere Werkstoffe (stärkere Anisotropie) gleich gut vorkonditionieren; die Speicherzahlen der Tabelle bei `NACHWEIS_MINDESTKANTE_MM` (1,0 und 1,25 mm „Speicher erschöpft") galten für SuperLU und sind mit dem iterativen Löser nicht neu gemessen. *Nicht mehr unbesehen gültig:* jede Nachweiszahl, die ohne PARDISO unter `automatisch` entstand, kam bisher aus SuperLU; Tests, die `loese_tetraeder` ohne Löserangabe rufen, rechnen jetzt iterativ.
2. **Aufräumen.** Keine Herleitung doppelt: AMG, Moden, Residuumprüfung kommen aus `fem/loeser.py`. Der Spike bleibt als Messquelle der Konstanten.
3. **Optimierung.** Keine über den Löserwechsel hinaus. Beobachtet, nicht geändert: In `loese_tetraeder` bleibt die volle Matrix `k` während des CG referenziert (`del k` in `_loese_iterativ` löst nur den lokalen Namen); die Spitze liegt aber im Zusammenbau, nicht hier.
4. **Richtigkeit.** Tests zuerst (`tests/test_pardiso_nachweis.py`: Nullraum der Moden mit Gegenprobe, iterativ gegen SuperLU, Ergebnisfelder, kein Rückfall bei Nichtkonvergenz; `tests/test_nachweis_am_netz.py`: Text, Berichtszeile, interne Konstanten). Angepasst: `test_automatisch_faellt_ohne_paket_auf_superlu_zurueck` heißt jetzt `test_automatisch_nimmt_ohne_paket_den_iterativen_loeser`. `python -m pytest`: 2.714 bestanden, 1 übersprungen (Exit 0); `ruff check` und `ruff format --check` über src, tests, spikes sauber (312 Dateien). Kein Commit.

## Produktlauf 1 mm mit iterativem Nachweis (07.11.2026)

Zweiter Produktlauf (`rechne`, `examples\.lauf_claude.yaml`, 1 mm, 150 Iterationen, 94 min): b1n schaltet bei Iteration 50 um (Grauanteil davor 0,283), Ende V_dil 0,5672 (ohne) gegen 0,5676 (mit Überhangfilter, -0,06 %), 84 bis 86 dünne Stellen (0,12 bis 0,13 %), Urteil beanstandet (Mindestdicke), wie beim ersten Produktlauf.

**Nachweis:** Im Lauf selbst scheiterte der iterative Löser einmal ("0 von 500 Schritten, Residuum 7,9e+02"). **Nicht reproduziert:** Fünf weitere Rechnungen am selben Ergebnis (vier einzeln, eine über `fortsetze` im Produktpfad) liefen sauber: 125 bis 146 Iterationen, Restresiduum unter 1e-8, Auslastung 0,0513 bis 0,0526, 311 bis 392 s, Prozessspitze 9,7 bis 10,1 GB. Im Produktpfad: Nachgiebigkeit 9,345 -> 9,598 N*mm (+2,71 %), Auslastung 0,05114 -> 0,05168 (+1,07 %), Bericht mit b1n-Abschnitt und Löserzeile. Ursache des einen Fehlers offen [A]: ungünstiges fTetWild-Netz (nicht deterministisch) wahrscheinlicher als der Aufruf; 0 Schritte bei Residuum 793 deutet auf eine unbrauchbare Matrix oder Eingabe. Das Netz des Fehlschlags wurde nicht gesichert. Vorschlag (nicht umgesetzt): bei Nichtkonvergenz Netz und Matrixkennzahlen (Zusammenhangskomponenten) mit in die Meldung nehmen.

**Feinste Voxelgröße:** unverändert aus dem Abschnitt vom 03.11.2026 (Produkt 1,0 mm; mit den Spike-Schaltern `--schlank --gc` 0,8 mm; 0,6 mm scheitert). Alle Voxel sind gleich große Würfel, eine Voxelkante für x, y, z.

## Geschwindigkeit der Iteration: Profil, Brücke aus, Glätter, Warmstart (07.11.2026)

Spike `spikes/iteration_profil.py` (Produktpfad, 1 mm, 270.525 Variablen, Checkpoint des zweiten Produktlaufs). **Die Messung war bis heute lückenhaft:** Sie umhüllte nur `AmgLoeser`, das Produkt rechnet mit `MehrgitterLoeser`; Lösen und Krylov standen auf 0,00 und die Löserzeit steckte im „Rest“. Behoben (Umhüllung von `MehrgitterLoeser`, dazu Anfangsresiduum je Lösung und `--grad`).

| je Iteration | Anlauf (p 1, β 1) | späte Phase (p 3, β 16) |
|---|---:|---:|
| gesamt | 21,4 s | 26,8 s (25 bis 30, steigend) |
| Überhangfilter rückwärts / vorwärts | 7,3 / 2,2 s | 7,6 / 2,0 s |
| Mehrgitter-Aufbau | 2,8 s | 2,9 s |
| Lösen Zustand (CG-Schritte) | 3,5 s (6) | 7,9 s (13,5) |
| Lösen Adjungierte (CG-Schritte) | 2,5 s (4,2) | 2,5 s (4) |
| MMA | 1,5 s | 2,3 s |

**Brücke aus** (`bruecken_laenge_mm: 0`, Winkel 45°): Anlauf 13,0 s (−39 %); Kette vorwärts 0,09 s, rückwärts 0,22 s. Späte Phase nicht gemessen (der Checkpoint gehört zur Konfiguration), erwartet rund −9 s [A]. **Überhangfilter ganz aus gibt es nicht:** 90° wird von `darstellbare_winkel` abgelehnt, die Konfiguration warnt nur „Filter aus“. Das wäre der vorgemerkte Haken (später, Nutzer 07.11.2026). Der Gewinn über „Brücke aus“ hinaus wäre rund 0,3 s.

**Glättergrad** (`TSCHEBYSCHOW_GRAD`, späte Phase, 3 Iterationen): Grad 2: 15,7 Schritte, Lösen Zustand 6,8 s, Iteration 26,1 s; **Grad 3 (heute): 13,5 / 7,9 s / 26,8 s**; Grad 4: 12,3 / 10,4 s / 30,3 s; Grad 5: 11,0 / 10,1 s / 29,3 s. Mehr Glättung spart Schritte, aber nicht Zeit; kein Hebel, heutiger Wert bleibt.

**Warmstart:** Anfangsresiduum ||b − A x0|| / ||b||. Anlauf: Zustand 0,5 → 0,19, Adjungierte 0,67 → 0,24. Späte Phase: **Zustand 0,86 bis 1,1 (nicht besser als kalt, 1,0)**, Adjungierte 0,02 bis 0,05. Ursache für den Bruch beim Zustand nicht untersucht [A] (weiche Leerstellen, deren Verschiebung bei kleinen Dichteänderungen springt?). Mögliche Folge: Startvektor extrapolieren, erwartet 1 bis 3 s je Iteration [A], nicht getestet.

**Nicht gemessen:** weniger Ankerpaare (Konzeptfrage: ändert das Ergebnis), MTOP, zweistufig grob → fein, Mehrkern am aktuellen Stand (früher 8 bis 14 %). MMA ist mit 1,5 bis 2,3 s kein Hebel.

## Schlanker Operator-Aufbau und Speichersägezahn im Produkt (08.11.2026)

Auftrag: die zwei Hebel aus „Feinste Voxelgröße der Optimierung“ (03.11.2026) ins Produkt übernehmen, damit 0,8 mm
läuft und 1 mm weniger Speicher braucht. Der Spike `spikes/feinste_voxel.py` bleibt unverändert; seine Schalter
`--schlank` und `--gc` sind für das Produkt jetzt überflüssig (das Produkt tut beides selbst bzw. braucht `--gc`
nicht mehr).

### Was geändert ist

- **Neu `src/strukturoptimierer/fem/zusammenbau.py`:** `nichtnullmuster` (reine Funktion) und `Zusammenbauer`.
  Rechnet `indices`, `indptr`, `datamap`, `bcadd` geschlossen aus der Gitterstruktur, blockweise (Herleitung nur
  dort, im Modulkopf). `__call__` rechnet wie pyMOTO 2.0.1 `AssembleGeneral.__call__` (Elementwerte, `np.add.at`
  über `datamap`, Lagerdiagonale = größter Eintrag der Elementmatrix), daher bitgleich. pyMOTO wird **nicht**
  gepatcht; es liefert weiter Gitter und `get_dofconnectivity`. Gegenüber dem Spike: `rang` per `cumsum` in int8
  statt int64 (kleiner, Ergebnis gleich), Prüfung der Zuordnung (3·Knoten + Richtung, nur Nachbarknoten je
  Element) und der Lagerliste (nicht leer, im Bereich, streng aufsteigend) mit deutschen Meldungen.
- **`fem/operator.py`:** `FEOperator` benutzt den `Zusammenbauer` für beide Zusammenbauer (`_mit_lagern`, das
  verzögerte `_ohne_lager`). Die Meldung bei leerer Lagerliste bleibt („mindestens einen gesperrten
  Freiheitsgrad“), ohne den Verweis auf pyMOTO.
- **Speichersägezahn, Ursache gefunden und behoben** (`fem/mehrgitter.py`): `v_zyklus` hatte eine innere rekursive
  Funktion `stufe`. Sie hält sich über ihre Closure-Zelle selbst (Zyklus Funktion ↔ Zelle), und die Zelle für `h`
  hängt daran -- damit blieb nach jedem Löser die ganze `Hierarchie` (feine Matrix, Grobmatrizen, Prolongationen,
  Restriktionen) liegen, bis Pythons Garbage Collector der Generation 2 lief. Gefunden mit
  `gc.set_debug(gc.DEBUG_SAVEALL)` nach jeder Iteration im Produktpfad bei 2 mm: je Iteration eine weitere
  `Hierarchie` und 7 `csr_matrix` im Zyklusmüll. Behoben durch eine Funktion auf Modulebene `_v_stufe(h, nummer,
  b, grad)`, Rechnung unverändert. Danach findet derselbe Test in den Iterationen 1 und 2 **0** unerreichbare
  Objekte (vorher wachsend). **Kein `gc.collect()` im Produkt** -- nicht nötig, also keine Kosten.
- **Tests:** `tests/test_fem_zusammenbau.py` (Bitgleichheit aller Felder und der Matrix gegen pyMOTO an sechs
  Gittern 1×1×1 bis 12×9×8, mit und ohne Lager, orthotrop/isotrop, zwei Skalierungen; Lager am ersten/letzten
  Freiheitsgrad; Blockgröße ohne Einfluss; Operator gegen pyMOTO-Referenz mit und ohne Lager; pyMOTO nach
  Benutzung unverändert; Fehlermeldungen). `tests/test_speicher_zyklen.py` (mit abgeschaltetem GC: Hierarchie wird
  über die Referenzzählung frei; `v_zyklus` hinterlässt keinen Zyklus; zwei Auswertungen der Funktionale mit
  Mehrgitter, Festigkeit und Warmstart hinterlassen keine Matrizen, Hierarchien oder Objekte des Pakets im
  Zyklusmüll). Gegenprobe: mit dem alten `mehrgitter.py` schlagen alle drei fehl.

### Messung (Produktpfad, 4 Iterationen, `examples/.lauf_claude.yaml`, nur `voxelgroesse_mm` ersetzt)

Messweise wie am 03.11. (`spikes/feinste_voxel.py` als Eltern-/Kindpaar, **ohne** `--schlank`/`--gc`),
Speicherwache auf System > 21 GB gesenkt. Spitze = `peak_wset` des Kindprozesses. Grundlast heute 9,6 bis
11,6 GB (03.11.: 7,8 bis 8,3 GB).

| h [mm] | Fassung | Operator [s] | vor der Schleife [s] | Iteration [s] (1. / Mittel 2.–4.) | Spitze [GB] | Ausgang |
|---:|---|---:|---:|---:|---:|---|
| 1,0 | Produkt 03.11. (pyMOTO) | 17,9 | 36,6 | 23,7 / 20,8 | 14,18 | läuft, System 21,8 GB |
| 1,0 | Spike schlank + gc 03.11. | – | – | 23,8 / 20,5 | 5,16 | läuft |
| 1,0 | Spike schlank + gc heute (alter Stand im worktree) | 8,2 | 11,2 | 26,2 / 23,5 | 5,16 | läuft |
| 1,0 | **Produkt neu** | **8,4** | **13,9** | **25,4 / 22,7** | **5,11** | läuft, System max. 14,6 GB |
| 0,8 | Produkt 03.11. (pyMOTO) | – | – | – | > 14,59 | Abbruch im Operator |
| 0,8 | Spike schlank + gc 03.11. | 15,1 | 60,2 | 53,9 / 47,8 | 9,74 | läuft |
| 0,8 | **Produkt neu** | **16,0** | **24,5** | **59,4 / 52,8** | **9,63** | **läuft**, System max. 20,2 GB (vorher 11,6) |
| 2,0 | Produkt alt (HEAD, worktree) | 2,6 | 5,6 | 2,8 / 2,7 | 2,45 | läuft |
| 2,0 | **Produkt neu** | **1,2** | **4,5** | **3,0 / 2,4** | **1,13** | läuft |

- **Bitgleich:** Die Nachgiebigkeit aller 4 Iterationen und das Endergebnis sind bei 2 mm gegen das alte Produkt
  (HEAD, pyMOTO-Zusammenbau, ohne Schalter) und bei 1 mm gegen den alten Stand mit Spike-Schaltern
  (`--schlank --gc`) bitgleich (`repr` der Gleitkommazahl gleich; 1 mm: 10,897442792332448 … 9,328137055532725,
  Ende 8,993947149942596). 0,8 mm hat keine alte Gegenrechnung (die Rohdaten vom 03.11. sind verloren, das alte
  Produkt läuft dort nicht).
- Der Sägezahn ist weg: Arbeitssatz nach jeder Iteration bei 1 mm konstant 2,85 GB (alt mit `gc.collect()` nach
  der Rückmeldung 4,08 GB), bei 2 mm 0,71 GB konstant (alt ohne Schalter 0,90 → 1,08 → 1,28 → 0,90 GB).
- Iterationszeiten heute 5 bis 10 % über dem 03.11.; der alte Stand mit denselben Schaltern ist am selben Tag
  genauso langsam (1 mm: 23,5 gegen 22,7 s). Die Abweichung liegt also an der Rechnerlast, nicht an der Änderung.
- „vor der Schleife“ ist hier aus den Zeitstempeln gerechnet (Beginn der ersten Iteration minus Ende der Aufgabe);
  ob die Spalte vom 03.11. genau dasselbe abgrenzt, ist nicht nachgeprüft [A]. Der Operator allein ist
  vergleichbar (eigener Messpunkt): 1 mm 17,9 → 8,4 s.

### Gemessen und angenommen

Gemessen: alle Zahlen der Tabelle (je ein Lauf); Bitgleichheit bei 2 und 1 mm; Ursache des Sägezahns (Zyklusmüll
vor und nach der Änderung, 2 mm); Bitgleichheit des Zusammenbauers an kleinen Gittern (Tests). [A]:

- Bitgleichheit bei 0,8 mm ist aus der Bauart geschlossen (dieselbe Rechnung, an kleinen Gittern und bei 1/2 mm
  geprüft), nicht gemessen.
- Zyklusfreiheit nur für den Pfad geprüft, der in 3 Iterationen bei 2 mm läuft (Mehrgitter, Festigkeit,
  Warmstart). Nicht durchlaufen: Rückfall auf AMG, robuste Formulierung b1n nach der Umschaltung, Nachrechnung,
  Nachweis am Netz. Dort kann es weitere Zyklen geben.
- Der Sägezahn über 150 Iterationen ist nicht gemessen; nach der Ursache sollte er nicht mehr auftreten.
- Die Spitze bei 0,8 mm (9,63 GB) entsteht in den Iterationen; mit 11,6 GB Grundlast blieb das System bei
  20,2 GB, also knapp unter der Wache. Mit mehr Grundlast wird 0,8 mm eng.

### Durchsicht

1. **Analyse.** Geändert: Zusammenbau des Operators (neues Modul), V-Zyklus ohne Closure. Gemessen siehe oben.
   Nicht mehr unbesehen gültig: die Tabelle „Ergebnis im Produktpfad“ vom 03.11. (Spitze 14,18 GB, 0,8/0,9 mm
   Abbruch) und Punkt 1 und 2 von „Was daraus folgt“ (umgesetzt); der Test-Docstring in
   `test_fem_operator.py::test_der_zusammenbauer_ohne_lager_entsteht_erst_bei_bedarf` nennt noch die
   pyMOTO-Zahlen (2212/1166 MB, 153.600 Elemente) -- als Begründung weiter richtig in der Richtung, die Zahlen sind
   alt.
2. **Aufräumen.** Kein toter Code im Produkt: `pym.AssembleGeneral` wird im Produkt nicht mehr aufgerufen, nur
   noch in den Tests als Referenz. Der Spike behält seine Fassung (Messwerkzeug, Rohdaten vom 03.11.
   nachvollziehbar); die Herleitung steht im Produkt nur in `fem/zusammenbau.py`.
3. **Optimierung.** Gemessen vorher/nachher siehe Tabelle (Spitze 1 mm 14,18 → 5,11 GB, Operator 17,9 → 8,4 s).
   Nicht angefasst, nur als mögliche nächste Stelle: `np.add.at` im Zusammenbau je Iteration (1,08 s bei 1 mm am
   03.11.), `indices` und `datamap` in int32 (würde je Iteration die Umwandlung in SciPy sparen und `datamap`
   halbieren) -- ohne eigene Messung keine Änderung.
4. **Richtigkeit.** `python -m pytest`: 2756 bestanden, 1 übersprungen, Exit-Code 0 (8 min 5 s). `ruff check` und
   `ruff format --check` über `src tests spikes` sauber. Durchsicht gegen die Quelle: `pymoto/modules/assembly.py`
   (2.0.1, Methode „manual“, Lagerbehandlung `bc_inds`/`bcadd`, `__call__`) gelesen; Reihenfolge von `bcadd`
   folgt der Lagerliste, `datamap` wird für Einträge mit gesperrter Zeile **oder** Spalte auf `bcadd[0]` gelenkt --
   beides nachgebaut. Anders als pyMOTO verlangt der Zusammenbauer eine streng aufsteigende Lagerliste (der
   Operator liefert sie mit `np.unique`).

## Aufräumen: Platz, Spikes, Verweise (08.11.2026)

Auf Bestätigung des Nutzers. **Platz:** Projektordner von 3,77 GB auf 0,38 GB. Gelöscht (alle nicht im Git, nirgends im Code oder Dokument gebraucht, neu erzeugbar): sieben Netz-Vergleichsordner in `ergebnisse/` (1,9 GB), Z88-Installer, ZIP und Quellen in `downloads/` (1,4 GB), `spikes/_abbruch`, `_aenderung`, `_ausgabe`, `_m7_abnahme`, `.mypy_cache`, `__tracked_surface.stl`, Z88-Logs und -Steuerdateien im Projektordner. **Behalten:** die 1-mm-Bezugsläufe `ergebnisse/amg_150_*`, `hybrid_*` (Spikes und der Kommentar in `fem/loeser.py` verweisen darauf), die Z88-Lizenzdateien (Beleg der Lizenzprüfung).

**Spikes:** 45 von 101 Dateien in `spikes/` kommen nach `spikes/archiv/` (`git mv`, mit Hinweisdatei). Kriterium: Der Dateiname kommt in keinem Test, in `src`, `scripts`, `pyproject.toml` und in keinem anderen Spike vor. Die 51 übrigen bleiben. **Nicht mitgeprüft:** Verweise im Arbeitsstand auf `spikes/<name>.py` für verschobene Dateien stehen weiter dort (Geschichte, nicht ändern); sie meinen jetzt `spikes/archiv/<name>.py`. Die dokumentierte doppelte Herleitung von Gl. 13 in den Mindestgrößen-Spikes ist nicht zusammengeführt (die Spikes laufen weiter als Messskripte).

**Nicht gemacht (Entscheidung beim Nutzer):** Zusammenfassen von `docs/arbeitsstand.md` (648 KB) und `docs/befunde.md` (292 KB). `ruff check`, `ruff format --check` über `src tests spikes` sauber; `test_umlaute` grün.


## Wandzahl und Wandbreite (08.11.2026)

Auf Freigabe des Nutzers (`docs/archiv/vorschlag_wandbreite.md`). **Geändert:** `druck.wandzahl` (ganze Zahl ab 2) und `druck.wandbreite_mm` als Alternative zu `min_durchmesser_xy_mm`; genau eine Quelle, sonst Abbruch mit Meldung. `DruckerVorgaben.min_durchmesser_xy_mm` enthält weiter den Wert (bei der neuen Eingabe d\_druck = 2 · Wandzahl · Wandbreite); `wandzahl` und `wandbreite_mm` sind nur Herkunft für Bericht und Rückschreiben. Eine Stelle für die Rechenuntergrenze und den größeren Wert: `wirksamer_mindestdurchmesser` in `core/problem.py` (dort auch `VOXELTEILER`), der Filterradius entsteht nur in `design.stufen.r_xy_der_aufgabe` (Lauf, Kette, Prüfansicht). Der Hinweis „Die Druckbarkeit verlangt ..., das Gitter löst erst ... auf“ ersetzt die zwei verschieden lautenden Faustregel-Warnungen (`core/problem.py` und `config/lesen.py`) durch einen Satz (`rechenhinweis`). Prüfansicht, Bericht (Eingaben) und Konsole nennen d\_druck samt Herkunft, d\_rechnen, was bindet, und R\_xy. Oberfläche und Druckerprofile unverändert (sie kennen nur `min_durchmesser_xy_mm`); die Netzprüfung misst gegen d\_druck.

**Verhaltensänderung für bestehende Konfigurationen:** Wo bisher h > d\_min/3 warnte, rechnet der Lauf jetzt mit R\_xy aus 3h statt aus d\_min (Gitter löst d\_min nicht auf). Konfigurationen mit h ≤ d\_min/3 sind unverändert. Der Konfigurations-Hash des Checkpoints deckt den Dateitext ab und sieht die neuen Felder.

**Gemessen:** nur Tests (`tests/test_wandbreite.py`), keine Läufe, keine Optimierung. **Angenommen \[A\]:** Arachne-Verhalten des Slicers (Linienbreiten variieren je Stelle); „je Seite“-Auslegung der Wandzahl; die Rechenuntergrenze 3h bleibt eine ungeprüfte Faustregel; `wandbreite_klein_mm` ist nicht gebaut (Arachne-Grenzen ungeklärt).

**Tests angepasst (Absicht unverändert):** Fünf Tests suchten die Warnung über das Wort „Drittel“ (`test_config` 2x, `test_core_problem`, `test_ui_eingabe` 2x, `test_ui_pruefansicht`) und suchen jetzt „Druckbarkeit“; `test_m4_abnahme` (Warnung der Aufgabe) ebenso; `test_optimize` bekam für eine Attrappe ein `gitter.h_mm`; `test_ui_eingabe` holt `VOXELTEILER` aus `core.problem`; `test_mindestgroesse_b1n`: unabhängige Vergleichskette nimmt den wirksamen Wert, der Umschaltlauf rechnet dieselbe Platte mit h = 0,5 statt 1. Vier Mechanismus-Tests auf wissentlich filterüberlasteten Gittern (h = 1 > d\_min/3: `test_kette_mit_filter` 3 Tests über den Abnahmelauf, `test_nachrechnung` 2) laufen unter `hilfen.alte_mindestdicke_regel()` (schaltet die Rechenuntergrenze für den Lauf ab); die Regel prüft `test_wandbreite.py`. Ein feineres Gitter derselben Platte (h = 0,5) wurde versucht und verworfen: 185 s je Test und die Konvergenz kippt trotzdem. Suite: 2796 bestanden, 1 übersprungen, Exit 0.

## Einheiten-Einstellung (08.11.2026)

**Geändert.** Neues reines Modul `ui/einheiten.py` (kein Qt, kein Zustand): Einheiten mit Faktor zur internen (25,4 mm je in; 4,4482216152605 N je lbf; 0,006894757293168 MPa je psi; 0,45359237 kg je lb), `nach_anzeige`/`nach_intern`, `stellen()` (Nachkommastellen aus `d >= log10(faktor/aufloesung)`, damit der Rundlauf intern -> Anzeige -> intern die Eingabegenauigkeit nicht überschreitet: 0,01 mm = 4 Stellen in Zoll), `formatiere`, `Einheitenwahl` (Länge mm/in, Kraft N/lbf, Spannung MPa/psi, Masse g/kg/lb; Voreinstellung metrisch). Neues Qt-Feld `ui/qt/einheitenfeld.py` (`EinheitenFeld`): merkt den **internen** Wert und rechnet nur zur Anzeige um, deshalb kein Drift beim Hin- und Herschalten. Einstellungsdialog bekam vier Auswahlfelder (getrennt, keine Gruppierung); das Fenster speichert sie in der Qt-Ablage (`einheit_laenge` usw.), global, nicht in der Projektdatei; ein ungültiger gemerkter Wert fällt je Größe auf metrisch. Konzept: ein Aufzählungspunkt im Oberflächenteil.

**Umgestellt (nur Anzeige und Eingabe):** Hauptfenster: Schichthöhe, Brückenlänge, kleinster Durchmesser XY, Zielmasse (Auswahlfeld g/kg/lb springt auf die gewählte Masse), Zeile unter dem Voxelschieber, Zusammenfassungen Optimierung und Drucker, Ausgangsmasse und erwartetes Bauteil, Statusmeldungen mit Offset und Radius beim Markieren. Markierdialog: Betrag, Offset, Kopfzeile (Radius, Länge, Kantenlängen). Lastendialog: Kräfte Fx/Fy/Fz, Offset, Kopfzeile ("in N" wird ersetzt). Materialdialog: alle Felder in MPa (E1, E3, G13, Xt, Xc, Zt, Zc, S).

**Nicht umgestellt:** Dichte (g/cm^3), Prozentfelder, Sicherheitsfaktor, Winkel, Querdehnzahlen; Prüfansicht (Texte mit mm/MPa); Beschreibungstexte der Auswahl in `ui/lasten.py` ("Zylinder r = ... mm"), Punktangaben (`_punkttext`) in Meldungen; Kalibrier-Protokoll ("Kalibrieren bei 2.00 mm"); Voxelschieber selbst (hat keine Zahl). YAML, Bericht, Konsole bleiben mm/N/MPa. Die Einheit der Markerdatei (`bauraum.einheit`) ist unberührt. Die Oberfläche schreibt weiter `min_durchmesser_xy_mm` (bekannt, unverändert).

**Gemessen:** nur Tests (`tests/test_ui_einheiten.py` 41, `tests/test_ui_einheiten_fenster.py` 25): exakte Faktoren, 100facher Rundlauf ohne Drift (rel. 1e-14), Stellenzahl, Rundlauf gerundete Anzeige innerhalb der halben Eingabeauflösung, Ablehnung unbekannter Einheiten, Dialog gibt nur zurück, Ablage lesen/schreiben, Suffix und Anzeige wechseln bei unverändertem internen Wert, 50 Umschaltungen ohne Änderung, Material bitgenau, Konfiguration aus dem Fenster unverändert. Zwei bestehende Tests angepasst (`test_sprache`: Attrappe des Dialogs bekam `gewaehlte_einheiten`, die Ablage-Sicherung deckt die neuen Schlüssel). Die Oberfläche wurde nicht von Hand geöffnet. **Angenommen \[A\]:** Die Eingabeauflösung je Feld (0,01 mm, 0,1 mm, 0,01 N, 10^-Stellen MPa) ist der bisherige Schritt des Feldes; 5 Stellen für lb und kg sind für Anzeigefelder mehr als nötig (Rundlaufregel gilt einheitlich); Masse-Bezeichner "g/kg/lb" ohne Unterscheidung lbm. Teststand siehe Abgabe (Teilmenge UI/Sprache: 382 bestanden; die volle Suite lief wegen eines parallelen Spike-Laufs nur bis 52 % ohne Fehler und wurde abgebrochen).

## Mindestgröße: R_xy = 4 mm bei 1 mm (Messung, 08.11.2026)

Offene Frage vom 04.11.: Reicht ein Radius zwischen 3 mm und der Formel (5,12 mm)? Fortsetzung ab dem v0-Vorlauf bei Iteration 50 (`hybrid_neu50`, mit Lastschutz), b1n, ero abgeschaltet (`--festigkeit aus`), 100 Iterationen, `--r-xy 4.0`, sonst wie der Lauf `b50`.

| | b1n R = 5,12 mm (`b50`) | **b1n R = 4,0 mm** |
|---|---:|---:|
| Netz < 3 mm | 0,129 % | **0,400 %** |
| Stellen | 86 | **182** |
| Brücken | 0 | 0 |
| Voxel ξ < 3 mm | 0,170 % | 0,293 % |
| dünne Voxel | 324 | 473 |
| c binär | 9,365 | 9,139 (−2,4 %) |
| Grau ξ | 2,05 % | 1,03 % |
| Median s je Iteration | 23,4 | 23,8 |
| Schleife | 2.619 s | 2.770 s |

**Gemessen:** ein Lauf je Radius; die Vorläufe sind gleich. **Folgerung:** Der Zusammenhang ist monoton (3 mm: 0,620 % im anderen Vorlauf, 4 mm: 0,400 %, 5,12 mm: 0,129 %). Die Formel R_xy = d_min/0,59 bleibt; ein kleinerer Radius spart nur etwas c (hier −2,4 %) und kostet das Drei- bis Fünffache an dünner Fläche. **Annahme [A]:** Die Streuung von Lauf zu Lauf ist nicht gemessen; der Vergleich 3 mm gegen die anderen beiden stammt aus verschiedenen Vorläufen (Vorlauf ohne Lastschutz am 04.11.). Beleg im Konzept ergänzt (Absatz „Mindestgröße“).


## Produktlauf 0,8 mm (08.11.2026, nachts)

**Gemessen:** `examples/.lauf_08.yaml`, 150 Iterationen, Start 02:26, Ende 05:24 (Rechenzeit der Schleife 2,79 h; Median 64,6 s je Iteration, späte Phase 56,9 s, schnellste 44,7 s, langsamste 137,9 s). Spitze System 22 GB bei 7,7 GB Grundlast, also etwa 14 GB für den Lauf (Wache stand bei 22,5 GB, Abstand klein). b1n schaltete bei Iteration 50 (Grauanteil 0,274 < 0,3); am Ende Grauanteil 0,022, Volumenanteil 0,5001, V_dil 0,5679 = V*_dil. Festigkeit: Auslastung 0,056 (Werkstoffwerte angesetzt, keine Aussage). Mindestdicke: 0,13 % der Fläche unter 3 mm (65 Stellen, beanstandet).

**Befund (neu):** Der Nachweis am Netz entstand nicht: Das auf 21 722 Dreiecke vergröberte Netz hatte 3 Kanten, die nicht zu genau zwei Dreiecken gehören (nicht dicht). Urteil daher „unvollständig“. Bei 1 mm trat das nicht auf. Ursache offen [A]: Vergröberung (Volumen +0,007 %) erzeugt Nichtmannigfaltigkeit, oder schon die Oberfläche des 0,8-mm-Ergebnisses.

**Annahmen [A]:** Spitzenspeicher und Zeit stammen aus einem Lauf, die Streuung ist nicht gemessen. Die 137,9 s Ausreißer sind nicht untersucht (vermutlich Konkurrenz mit anderer Last, nicht belegt).

**Durchsicht:** Analyse: 0,8 mm läuft im Produkt durch, kostet etwa 2,8 h; der Netznachweis ist die Schwachstelle. Aufräumen: nichts nötig. Optimierung: keine Änderung ohne Messung. Richtigkeit: Code unverändert, Suite zuletzt 2862 grün.

**Vorgemerkt:** Nachweis am 0,8-mm-Ergebnis mit anderer Vergröberung oder Reparatur der Kanten prüfen (Netz liegt in `scratchpad\nacht\p08\ergebnis.stl`).


### Nachtrag: Ursache des fehlenden Netznachweises bei 0,8 mm

**Gemessen:** Nicht die Vergröberung, sondern `_lies_haut`. Das Ergebnisnetz (116 503 Dreiecke) hatte schon vor der Vergröberung 3 offene Kanten: ein Sliver-Dreieck (drei Punkte auf einer Geraden, T-Kreuzung bei x = 12,43 mm) wurde als degeneriert gestrichen und hinterließ ein Loch. Reparatur: das Dreieck an der langen Kante wird am Mittelpunkt geteilt (`_schliesse_slivernaehte`, Fläche unverändert); Test `test_sliver_an_einer_t_kreuzung_laesst_kein_loch` (erst rot, dann grün). Das Netz ist danach dicht (116 504 Dreiecke).
Nachweis am 0,8-mm-Ergebnis danach: 193 790 Tetraeder, 874 812 Freiheitsgrade, iterativer Löser 144 Iterationen (Restresiduum 9,0e-9), 356 s, Spitze System 17,8 GB; Auslastung am Netz 0,0573 gegen 0,056 im Voxelmodell (+2 %). Nachgiebigkeit am Netz 9,66 N·mm; sie wurde ohne Vergleichswert gerechnet, ein Vergleich mit dem Voxelwert 11,085 ist nicht ausgewertet.
**Annahme [A]:** Dass dies die einzige Ursache ist, folgt aus dem einen Lauf; ob der Fehler bei 1 mm je auftrat, ist nicht geprüft. Der einzelne ungeklärte Fehlschlag des 1-mm-Nachweises (iterativer Löser) ist damit nicht erklärt. Die Reparatur deckt nur den Fall „Sliver zwischen zwei Dreiecken“; andere Löcher meldet weiter die Dichtheitsprüfung.
**Richtigkeit:** Suite 2863 grün, 1 übersprungen; ruff sauber.


### Nachtrag: Netz gegen Voxel bei 1 und 0,8 mm; Serie zum Einzelfehler

**Gemessen (je ein Lauf):** Nachgiebigkeit Netz gegen binarisiertes Voxelmodell +2,71 % bei 1 mm (9,345 -> 9,598 N·mm), +3,2 % bei 0,8 mm (9,364 -> 9,66 N·mm); Auslastung +1,07 % bei 1 mm, +2,3 % bei 0,8 mm (0,056 -> 0,0573). Das feinere Gitter liegt nicht näher am Netz. **[A]:** Je ein fTetWild-Netz, die Streuung zwischen Netzen ist nicht gemessen (die Tetraederzahl streut bei 1 mm um etwa ±1 %, siehe unten); der Unterschied 2,7 gegen 3,2 % ist damit nicht belegt. Die Voxelläufe sind zudem verschiedene Entwürfe.

**Gemessen (Einzelfehler des 1-mm-Nachweises):** 12 fTetWild-Netze desselben Ergebnisses (Spike `netzserie`, Scratchpad): alle zusammenhängend (1 Komponente), 182 903 bis 187 812 Tetraeder, 101 bis 127 s je Netz. Die Vermutung „abgetrennter Netzteil ohne Lager" ist für dieses Ergebnis damit nicht gestützt (12 von 12 unauffällig, zusammen mit den 5 früheren erfolgreichen Wiederholungen 17 Netze). **Offen [A]:** Ursache des einen Fehlschlags (Residuum 7,9e+02 nach 0 Schritten) bleibt unbekannt; die Diagnose in der Fehlermeldung (`komponenten_ohne_lager`) benennt sie, falls es wieder auftritt. Nicht geprüft: ob der Fehlschlag am Speicherdruck des laufenden Produktlaufs hing (anderer Aufrufkontext).


## Haken Brücke/Support (08.11.2026)

**Gebaut** (Entscheidung des Nutzers vom 03.11. und 08.11.: Tabelle wie im Konzept, Migration „fehlend = an, mit Hinweis"): `druck.bruecke_aktiv` und `druck.support_aktiv` in `DruckerVorgaben` (mit `ueberhangfilter_aktiv`, `wirksame_bruecken_laenge_mm`, `bruecke_ohne_wirkung`, `haken_fehlten`), in Konfiguration, Druckerprofil, Schreiben, Prüfansicht und Qt-Fenster (zwei Haken; Support aus sperrt Winkel, Haken Brücke und Länge; Brücke aus sperrt die Länge). Support aus: `baue_entwurfskette` lässt den Überhangfilter weg (drei Stufen; `stufe_volumen` und b1n kommen damit zurecht, `v_dil` und `v_dil_exakt` fallen zusammen), Netzprüfung Brücken entfällt (Schritt „bruecken": nicht angefordert), Warnung zu schwebenden geschützten Bereichen entfällt. Brücke aus: Filter mit Länge 0. Beispiele `beispiel_konfiguration.yaml` und `test1_kragarm.yaml` und die Testkonfiguration tragen die Haken; Konzept ergänzt.

**Gemessen (1 mm, Zustand a, Produktpfad, 6 Iterationen ohne die erste):** Support aus 12,14 s je Iteration gegen 21,4 s mit Filter und Brücke (−43 %); Brücke aus allein 13,0 s (−39 %). Der Rest ist Zustand/Adjungierte (CG 6 und 4 Schritte), MMA 1,6 s. **[A]:** Späte Phase mit Support aus nicht gemessen (mit Filter 26,8 s); ein Lauf je Zustand.

**Nicht geändert, vorgemerkt [A]:** Die Druckausrichtung (`stuetzbedarf` in `manufacturing/orientation.py`) wählt weiter nach dem Stützbedarf, auch bei Support aus; ob dort bei Support aus anders zu werten ist, ist offen. Die Oberfläche kennt die Wandfelder weiterhin nicht (bekannt). Die Ergebnisqualität bei Support aus (Masse, Steifigkeit gegen mit Filter) ist nicht gemessen.

**Richtigkeit:** 2888 Tests grün, 1 übersprungen, ruff sauber; neue Tests `tests/test_haken.py` (Tabelle, Kette, Lesen, Schreiben, Profil, Fenster).


## RAM-Begrenzer (08.11.2026)

**Gebaut:** `optimize/speichergrenze.py` (Schätzung aus der Elementzahl, Vergleich mit dem freien Speicher über `GlobalMemoryStatusEx`), Prüfung in `rechne_projekt` direkt nach dem Aufbau; Abbruch mit Meldung vor dem Start, wenn die Optimierung (16,1 GB je Million Elemente × 1,15) nicht in den freien Speicher passt; Warnung, wenn nur die Spitze des ganzen Laufs nicht passt; `--speicher-ignorieren` bei `rechne` und `fortsetze`. Die Oberfläche zeigt bei Abbruch die Meldung (kein Schalter dort). Tests `tests/test_speichergrenze.py` und `TestDieSpeichergrenze` in `tests/test_laufkennung.py`.

**Gemessen** (Grundlage der Koeffizienten): Optimierung 1 mm 5,11 GB, 0,8 mm 9,63 GB; Nachweis 9,9 und 10,2 GB; Produktlauf 0,8 mm 14,3 GB über der Grundlast. **[A]:** Alle Koeffizienten von einem Bauteil; die Nachweisspitze hängt an der Tetraederzahl des Teils und ist hier eine Konstante; „plus 0,4 mal Optimierung" ist an einem Punkt angepasst; der Abbruch ist nicht an einem Lauf nahe der Grenze erprobt (nur mit eingesetztem freiem Speicher getestet).


## Warmstart des Zustands mit Extrapolation (08.11.2026)

**Frage:** Bringt der Startvektor u1 + a·(u1 − u0) statt u1 für den Zustand in der späten Phase etwas (offen aus der Profilierung: Anfangsresiduum bei Warmstart ≈ 0,9 bis 1,1)?

**Gemessen** (1 mm, Zustand b, Iterationen 151 bis 156, Produktpfad, je Lauf ungestört gemessen, n = 6 ohne die erste): ohne Extrapolation 25,96 s je Iteration, CG-Schritte Zustand 14,0; a = 1,0: 26,50 s, 13,5 Schritte (Streuung 8 bis 19); a = 0,5: 27,52 s, 13,8 Schritte (10 bis 18). Die Adjungierte ist in allen drei Läufen gleich (5,2).

**Ergebnis:** Kein Gewinn. Die Schrittzahl ändert sich um höchstens 0,5, die Zeit liegt innerhalb der Streuung (Spanne eines Laufs 24,7 bis 28,6 s), der Mittelwert ist eher schlechter. Der Hebel „Warmstart für den Zustand" ist damit abgehakt; das Anfangsresiduum bleibt bei etwa 1, weil sich die Steifigkeit zwischen Iterationen zu stark ändert. **[A]:** je ein Lauf, sechs Iterationen, nur Zustand b bei einem Bauteil; der Spike-Schalter ist nicht übernommen (Änderung am Skript zurückgenommen).


## Zeilenblock-Threads im Mehrgitterlöser (08.11.2026)

**Gebaut:** `fem/parallel.py` (`ParallelCsr`, `parallelisiere`; `THREADS = 4`, `THREAD_SCHWELLE = 100 000` Zeilen) und Einbau in `MehrgitterLoeser`: Stufenmatrizen, Prolongationen, Restriktionen und das äußere CG-Produkt mit mehr als 100 000 Zeilen rechnen in vier Zeilenblöcken auf einem gemeinsamen Thread-Pool; Aufbau (Galerkin, Lanczos) bleibt auf den scipy-Matrizen. Keine neue Abhängigkeit. Die Blöcke sind Ansichten (der Konstruktor von `csr_matrix` kopierte auch mit `copy=False`; deshalb werden `data`, `indices`, `indptr` zugewiesen). Tests `tests/test_fem_parallel.py` (bitgleich, nichtquadratisch, leere Zeilen, Ansichten, Löser bitgleich mit und ohne Threads).

**Gemessen** (1 mm, Zustand b, Iterationen 151 bis 156, Produktpfad, ungestört): 23,04 s je Iteration gegen 25,96 s ohne Threads (−11,2 %); CG-Schritte und Nachgiebigkeit je Iteration **identisch** (z. B. c = 9,3483 / 9,3294 / 9,3190). Das entspricht der Messung im Archivspike (8 bis 14 %). **[A]:** je ein Lauf je Variante; Speicherspitze mit Threads nicht gemessen (die Blöcke sind Ansichten, es kommen nur Zeigerfelder dazu); Frühphase und 0,8 mm nicht gemessen; der Gewinn hängt an der Speicherbandbreite des Rechners.

**Nicht umgesetzt (gemessen oder bewertet):** Threads im Überhangfilter bringen nichts, weil eine Schicht bei 1 mm nur 4 131 Zellen hat und der feste Aufwand je NumPy-Aufruf zählt (dort ist schon gebündelt). Offen bleibt float32 (verlangt eine Abweichung von „float64" im CLAUDE.md, nur als Vorschlag).

**Richtigkeit:** 2919 Tests grün, 1 übersprungen; ruff sauber.


## B1: Ansicht „Optimierter Körper" (08.11.2026)

> **Überholt am 09.11.2026:** Die Ansicht Optimierter Körper entfällt (dieselbe wie Ergebnis für den Nutzer); die Datei `ergebnis_optimiert.stl` bleibt für den STEP-Export. Siehe den Abschnitt Darstellung, zweite Runde.

**Gebaut** (erster Baustein aus `docs/archiv/vorschlag_cad_offsetkoerper.md`): `Fertigstellung.netz_optimiert` hält das Netz **vor** dem Einsetzen der CAD-Geometrie (dasselbe Objekt wie `netz`, wenn der Boolean nicht lief). Der Lauf schreibt es als `ergebnis_optimiert.stl` in den Ergebnisordner, nur wenn der Boolean lief (sonst wäre es gleich `ergebnis.stl`). Das Fenster bietet nach dem Lauf neben „Entwurfsraum" und „Ergebnis" die Ansicht „Optimierter Körper"; ein neuer Aufbau entfernt beide Einträge, ein zweiter Lauf doppelt sie nicht. Tests: `TestDasNetzVorDemCad` in `tests/test_fertigstellen.py` und `tests/test_laufkennung.py`, `TestDerOptimierteKoerper` in `tests/test_ui_fenster.py`. Die Ansichten heißen jetzt: Entwurfsraum (Original mit Markierungen), Ergebnis (mit CAD-Teilen), Optimierter Körper (ohne).

**[A], nicht gemessen:** Die Ansicht „Entwurfsraum" gilt hier als „Originalkörper"; ein reiner Original-Ansichtsmodus ohne Markierungen ist nicht gebaut. Das Netz der Optimierung wird nicht auf Dichtheit geprüft (der Befund gehört weiter zu `ergebnis.stl`). Ältere Ergebnisordner haben die Datei nicht; dort fehlt der Eintrag.

**Richtigkeit:** 2926 Tests grün, 1 übersprungen; ruff sauber.


## B2/B3-Machbarkeit: exakte Zonenkörper aus dem STEP (Messung, 08.11.2026)

**Frage** (`docs/archiv/vorschlag_cad_offsetkoerper.md`): Lassen sich die geschützten Zonen exakt aus dem STEP ausschneiden und mit dem optimierten Netz zu einem dichten Netz vereinigen? Spike `spikes/b2_offsetkoerper.py` (Beispielteil `examples/Test 1.step`, `test1_kragarm.yaml`, 2 mm Voxel, 40 Iterationen, Netz aus `ergebnis_optimiert.stl` von B1; drei Hohlzylinder-Zonen).

**Gemessen:**
- **Schneiden in OpenCASCADE** (Common des STEP-Körpers mit dem Hohlzylinder): 0,01 s je Zone; das Volumen stimmt mit der Rechnung überein (1884,956 / 1884,956 / 4241,150 mm³; die Zonen liegen hier ganz im Bauteil).
- **Facettieren** mit Sehnenfehler 0,01 mm: 552 / 552 / 756 Dreiecke, je Zone dicht, 0,05 s; das Netzvolumen liegt systematisch um 0,11 % unter dem exakten (Sehnenfehler).
- **Vereinigen (Option A):** (optimiertes Netz − um 0,05 mm eingerückte Zone) vereinigt mit dem exakten Körper, dann geschnitten mit dem CAD: 0,4 s, **ein dichter, gültiger Körper** (1 Teil, 0 Kanten mit anderer Flächenzahl als 2, Umlaufsinn einheitlich, `is_volume`). Ein Einrücken von 0,3 mm statt 0,05 mm ändert das Ergebnis nicht.
- **Wie genau die Zone gefüllt ist** (Anteil der exakten Zone, der im fertigen Netz liegt): Option A 99,99 % in allen drei Zonen; der heutige Weg mit Voxelzonen **88,5 bis 92,6 %** (Wandstärke 3 mm bei 2 mm Voxeln). Gesamtvolumen: A 109 674 mm³, heute 108 863 mm³ (+0,75 %, im Wesentlichen die fehlende Zone).
- Beobachtung: Das vom heutigen Weg gespeicherte Netz hatte nach dem STL-Export zwei Kanten mit anderer Flächenzahl als 2 und einen Teil mit Volumen 0; Option A nicht. **[A]:** am STL-Rundlauf des Spikes beobachtet, nicht am Lauf des Programms; der Befund des Programms (`schreibe_stl`) wurde nicht verglichen.

**Folgerung:** B2/B3 sind machbar, schnell und messbar genauer als die Voxelzonen. Die Einrück-Überlappung (eine kleine Verkleinerung der abgezogenen Zone) vermeidet aufeinanderliegende Flächen.

**Nicht gemessen [A]:** (1) Zonen, die nicht ganz im Bauteil liegen oder das Bauteil schneiden (Common ändert dann die Form); (2) andere Auswahlarten als Hohlzylinder (Zylinder, Quader mit und ohne Drehung, Ebene mit Offset, Markerdatei; die letzte hat keinen B-Rep und bleibt beim Voxelweg); (3) Lager und Kräfte mit Offset (Kisten aus angeklickten Flächen); (4) die STEP-Ausgabe (B4: facettierter B-Rep und Vereinigung in OpenCASCADE); (5) ein Bauteil mit gedrehter Lage (hier nur `flach`, Drehung über `netz_hin`); (6) feinere und gröbere Voxel; (7) die Wirkung auf den Nachweis am Netz.

**Durchsicht:** Analyse: gemessen sind 1 Bauteil, 3 Zonen, 1 Auswahlart. Aufräumen: Spike bleibt (Grundlage für B2/B3). Optimierung: nicht nötig, 0,4 s. Richtigkeit: Spike mit ruff formatiert; Produktcode unverändert.


## B4-Machbarkeit: STEP-Ausgabe mit exakten Körpern (Messung, 08.11.2026)

**Anlass:** Der Nutzer legt Wert darauf, dass die Offset-Bereiche (und die Außenflächen des Originals) in der Ausgabe wieder **exakte CAD-Geometrie in einer STEP-Datei** sind, damit man das Ergebnis in einem CAD-Programm weiterverwenden kann; beim STL-Export werden beide Teile zu Netzen und zu **einem** STL-Körper vereinigt. Spike `spikes/b4_step_ausgabe.py` (gleiches Beispielteil, 2 mm Voxel, 40 Iterationen).

**Weg, der funktioniert:** (1) optimiertes Netz minus um 0,05 mm eingerückte Zonenkörper (Mesh-Boolean) -> (2) facettierter B-Rep in OpenCASCADE (je Dreieck eine ebene Fläche, `BRepBuilderAPI_Sewing`, **alle** Schalen in einen Körper, denn die eingerückten Zonen sind Hohlräume; danach `ShapeFix_Shape`) -> (3) `Fuse` mit den exakten Zonenkörpern -> (4) `Common` mit dem exakten STEP-Körper -> (5) STEP schreiben.

**Gemessen (23 728 Dreiecke):** Facettierter Körper 23,6 s (Flächen 2,6 s, Vernähen 9,5 s, Reparatur 11,2 s; roh ungültig, repariert gültig; 8 Schalen), Volumen 102 265 mm³. Fuse 13,7 s, Common 5,2 s. Ergebnis **gültig** (BRepCheck), Volumen **109 672,0 mm³**, im Mesh-Weg (B2/B3) 109 674,0 (0,002 % Unterschied); nach dem Wiederlesen aus der STEP-Datei gleiches Volumen, gültig. Inhalt: 19 933 Flächen, davon **21 exakte Zylinderflächen** (Bohrungen und Zonen) und 19 912 ebene (Facetten und die ebenen CAD-Flächen). **Dateigröße 54,7 MB**.

**Gescheitert (und warum):** (a) Nur die erste Schale zu nehmen verlor die Hauptschale (Volumen 160 mm³ statt 102 265). (b) Ein Fuse mit dem Netz, das die facettierte Zone schon enthält (Option A aus B2/B3), lieferte ein falsches Volumen (6 127 mm³): Die Facetten der Zone liegen bis auf den Sehnenfehler (0,01 mm) auf der exakten Fläche, der Boolean-Algorithmus verliert dort. Die Überlappung durch das Einrücken (0,05 mm) ist deshalb nötig, nicht nur Schönheit. (c) Das Vernähen allein ergibt wegen vereinzelter dünner Dreiecke (kleinste Fläche 7e-9 mm²) einen ungültigen Körper; Verschweißen der Knoten (Toleranz 1e-3 mm) macht das Netz undicht, `ShapeFix_Shape` repariert dagegen.

**Wirkung auf die Folgerung zu B2/B3:** Der STL-Weg (Mesh-Boolean) und der STEP-Weg teilen den Anfang (Zonen exakt aus dem STEP, eingerücktes Abziehen); der STEP-Weg bleibt im B-Rep, der STL-Weg tessellierte die exakten Körper und vereinigt als Netz.

**Nicht gemessen [A]:** (1) Zeit und Dateigröße bei feinerem Gitter: bei 0,8 mm liegt das Netz bei etwa 116 000 Dreiecken, also grob das Fünffache (Vernähen und Reparatur wachsen vermutlich stärker als linear); (2) wie ein CAD-Programm die 55-MB-Datei mit 20 000 Flächen lädt (Solid Edge, SolidWorks u. a. nicht getestet); (3) Verkleinerung der Datei (Netz vereinfachen, ebene Nachbardreiecke zusammenfassen); (4) andere Auswahlarten und Zonen, die das Bauteil anschneiden (wie bei B2/B3); (5) Wirkung auf den Nachweis am Netz.


## B2/B3/B4 gebaut: exakte CAD-Körper und STEP-Export (08.11.2026)

**Gebaut** (Nutzer, 08.11.2026: alle geschützten Bereiche und Offset-Körper kommen als exakte CAD-Körper zurück, in der **STEP-Ausgabe** wichtigstes Ziel; **STL-Export** vereinigt alles zu **einem** Netzkörper; STEP **nur beim Export**):
- `postprocess/cad_koerper.py`: `Zonenform` (Hohlzylinder, Quader, auch gedreht und aus dem Offset an einer Fläche), `eingerueckt` (0,05 mm), exakte Zone aus dem STEP (`exakte_zone`: Common), `facettiere` (Sehnenfehler 0,01 mm), `facettierter_koerper` (alle Schalen, `ShapeFix_Shape`), `zonen_fuer_netz` (STL-Weg) und `exportiere_step` (STEP-Weg: Netz minus eingerückte Zonen, facettierter B-Rep, Fuse mit den exakten Zonen, Common mit dem exakten Original, STEP schreiben).
- **STL-Weg im Lauf:** `fertiges_netz(..., zonen_exakt=)` und `setze_cad_wieder_ein(..., ausgespart=, geschuetzt_zugeschnitten=)`; bei STEP-Bauteil mit geschützten Bereichen setzt der Lauf die exakten Zonen statt der Voxelzonen ein (`projekt._exakte_zonen`), sonst oder bei Fehler Voxelzonen mit Warnung im Bericht.
- Der Lauf schreibt `ergebnis_optimiert.stl` (B1) und `export_info.json` (Bauteil, Lage, Drehung, Zonen; in sich vollständig).
- **Export:** `step_export.exportiere_ergebnis_step`, CLI `export-step ORDNER [--ziel DATEI]`, Menüpunkt „Ergebnis als STEP exportieren ..." (eigener Faden, nur mit Netz und Angaben).
- Tests: `tests/test_cad_koerper.py` (23), `tests/test_step_export.py` (7, ganzer Weg), Erweiterungen in `test_postprocess_boolean.py`, `test_fertigstellen.py`, `test_ui_fenster.py`.

**Gemessen am Produktlauf** (`test1_kragarm.yaml`, 2 mm, 40 Iterationen, ohne Nachweis): Die drei Zonen kommen exakt (1885,0 / 1885,0 / 4241,2 mm³), Netz 109 703,8 mm³; der Export brauchte **43 s** (facettierter Körper 17,7 s, Vereinigen und Schneiden 17,4 s), 19 933 Flächen, **54,7 MB**, Volumen 109 672,0 mm³ (0,03 % unter dem Netz, Sehnenfehler), Körper gültig, aus der Datei wieder lesbar.

**[A], nicht gemessen:** Zonen, die das Bauteil anschneiden (Schnitt im Test mit Quader, am Produkt nicht); Offset-Quader aus der Oberfläche (gedrehter Quader nur im Test); feines Gitter (Zeit und Größe wachsen mit der Dreieckszahl, bei 0,8 mm etwa das Fünffache der Dreiecke); Laden der 55-MB-Datei in einem CAD-Programm (Nutzer soll `ergebnis.step` öffnen); Verkleinern der Datei; Nachweis am Netz mit exakten Zonen; STL-Bauteile haben keine exakten Körper und bleiben bei den Voxelzonen; Zonen ohne Überlappung mit dem Bauteil werden gemeldet und übersprungen.

**Durchsicht:** Analyse: Die Voxelzonen füllten bei 2 mm nur 88,5 bis 92,6 % der Zone, das ist jetzt behoben (STEP-Bauteile). Aufräumen: Spikes `b2_offsetkoerper.py` und `b4_step_ausgabe.py` bleiben als Messgrundlage; `zonennetz` bleibt für STL-Bauteile. Optimierung: nicht gemessen nötig. Richtigkeit: 2966 Tests grün, 1 übersprungen, ruff sauber.


### Nachtrag: Spitzen im STEP und dünne Wände (08.11.2026)

**Anlass:** Der Nutzer fand im ersten STEP (Kurzlauf mit 40 Iterationen) kleine Spitzen und dünne Wände. Die Punkte lagen auf der Oberfläche (Fusion-Koordinaten = CAD-Koordinaten, Abstand 0,001 mm).

**Gemessen:** Die Spitzen waren schon im optimierten Netz **vor** dem CAD-Einsetzen (43 bis 49 mm von jeder Zone entfernt), also keine Fehler des Exports. Knoten mit nur vier Dreiecken und Flächenwinkeln von 146 bis 155 Grad: Nadeln aus der Isofläche eines noch grauen Entwurfs (Grauanteil 40 %, b1n nicht eingeschaltet, 7,31 % der Schnittfläche dünner als 6 mm). Im vollen Lauf (150 Iterationen, 6,1 min, b1n ab Iteration 51, Grauanteil 2,45 %): **0** Knoten mit Normalenwinkel über 120 Grad (vorher 29), Nutzer: „jetzt sieht das Teil sauber aus". Export des vollen Laufs 31 s, 12 876 Flächen, 36,6 MB.

**Dünne Stellen im vollen Lauf:** 5,56 % der Schnittfläche (386 Stellen) dünner als 6 mm; **5,47 % davon liegen an den geschützten Ringen** (Wand 3 mm, vom Programm geschützt und nach Konzept von der Mindestdicke-Regel ausgenommen), nur **0,09 %** (11 Stellen) frei im optimierten Teil (größte 242 mm² bei x 68,5, y 16,1, z 70,4). **Befund:** Die Prüfung am fertigen Netz kennt die geschützten Bereiche nicht und meldet sie mit; das Urteil „beanstandet" ist dadurch zu streng. **Vorschlag, Entscheidung des Nutzers steht aus:** Stellen in geschützten Zonen aus der Prüfung nehmen oder getrennt ausweisen.

**[A]:** ein Bauteil, ein Lauf; ob die 11 freien Stellen mit den vom Nutzer gesehenen dünnen Wänden übereinstimmen, ist nicht geklärt.


## STEP-Export bei 0,8 mm gemessen und beschleunigt (08.11.2026)

**Gemessen** (0,8-mm-Ergebnis des Nachtlaufs, neu fertiggestellt mit dem Weg der exakten Zonen; ein gedrehter Quader als geschützter Bereich, aus dem Offset an einer Fläche): Netz 113 320 Dreiecke im Ergebnis, 139 974 im optimierten Netz; Fertigstellen 9 s. Der gedrehte Quader kam als exakter Körper (5 625,0 mm³) zurück. **STEP-Export 310 s**, 107 605 Flächen, **290,2 MB**, Volumen 139 037,1 mm³ (STL 139 070,3). Verteilung: Zonen 0,3 s, facettierter Körper 202 s, Vereinigen und Schneiden 57 s, Rest Prüfen und Schreiben.

**Zerlegung des facettierten Körpers** (134 376 Dreiecke): Flächen bauen 15 s, **Vernähen 110 s**, Prüfen roh 16 s (ungültig), **Reparatur `ShapeFix_Shape` 53 s**, Prüfen danach 16 s. Gegenüber 31 000 Dreiecken (9,5 s Vernähen, 11 s Reparatur) wachsen beide stärker als linear.

**Varianten:** (a) Vernähtoleranz 1e-3 statt 1e-4 mm: Vernähen unverändert 110,7 s, kein Gewinn. (b) Dünne Dreiecke vorher zusammenziehen (Höhe unter 1e-3 mm: 4 von 134 376; unter 1e-2 mm: 180): der Körper bleibt ungültig; mit der Schwelle 1e-2 wird das Netz undicht (einfaches Zusammenziehen zerstört dort die Topologie), nicht weiterverfolgt. (c) **Ganz ohne Reparatur:** Ergebnis gültig, Volumen 139 037,1 mm³ und 107 605 Flächen **gleich** wie mit Reparatur, Export **228 s** (−26 %).

**Umgesetzt:** `exportiere_step(..., reparieren=None)`: zuerst ohne `ShapeFix_Shape`; ist das Ergebnis ungültig oder das Volumen außerhalb von 0,95 bis 1,01 mal dem erwarteten (Netz ohne Zonen plus exakte Zonen), noch einmal mit Reparatur (`True`/`False` erzwingt eines). Gegenprobe im Programm: 228 s (125 s facettierter Körper, 56 s Vereinigen und Schneiden). Tests `TestReparatur` in `tests/test_cad_koerper.py` (gleiches Volumen mit und ohne, Wiederholung bei ungültigem Ergebnis, erzwungene Reparatur nur einmal).

**Wo die Zeit bleibt:** Vernähen 110 s (nicht schneller mit größerer Toleranz), Vereinigen und Schneiden 56 s, Prüfen 16 s. **Offen:** Weniger Dreiecke für den STEP würde Vernähen und Boolean überproportional kürzen (brauchte ein Vereinfachungsverfahren; in der Umgebung ist keines installiert, neue Abhängigkeit nur nach Rückfrage und Lizenzprüfung); lokales Boolean nur an Zonen und Rand; Dateigröße 290 MB bei 0,8 mm. **[A]:** ein Bauteil, je ein Lauf; Verhalten bei anderen Netzen (Rückfall auf die Reparatur ist vorgesehen, an echten Netzen nicht ausgelöst); Laden der 290-MB-Datei in einem CAD-Programm nicht getestet.

**Richtigkeit:** 2969 Tests grün, 1 übersprungen, ruff sauber.


## Stufe A: Auflösung vor dem STEP-Export (08.11.2026)

**Gemessen** (0,8-mm-Ergebnis, 139 974 Dreiecke, `spikes`-frei im Scratchpad): Netzvereinfachung mit `vtkQuadricDecimation` (`pyvista.PolyData.decimate`, Volumenerhaltung) gegen `decimate_pro`: 50 % weniger Dreiecke 0,002 / 0,004 mm (99 % der Fläche / schlimmster Punkt), 75 % weniger 0,012 / 0,024 mm, 90 % weniger **13 996 Dreiecke, 0,036 / 0,079 mm, Volumen +0,02 %, dicht, 1,2 s**. `decimate_pro` bei 90 %: 0,34 / 0,74 mm und undicht, deshalb nicht gewählt.

**Gebaut:** `postprocess/vereinfachen.py` (`vereinfache(netz, max_abweichung)`: Halbierung auf die größte Reduktion, die die Schranke hält und das Netz dicht lässt; `max_abweichung_mm` an 20 000 Stichprobenpunkten je Netz, fester Samen), `exportiere_step(..., aufloesung_mm=)`, `step_export` (Standard `AUFLOESUNG_STANDARD_MM = 0.05`), CLI `export-step --aufloesung MM`, Abfrage im Fenster nach dem Dateinamen (0 = volle Auflösung). Keine neue Abhängigkeit (VTK kommt über pyvista aus dem Export-Paket). Tests `tests/test_vereinfachen.py` (11), `TestAufloesung` in `test_cad_koerper.py`, Fenstertest.

**Gemessen im Programm** (derselbe Lauf, Standard 0,05 mm): Vereinfachung 139 974 auf **25 414** Dreiecke, größte gemessene Abweichung 0,039 mm (25,8 s, davon die Suche); facettierter Körper 12,2 s, Vereinigen und Schneiden 9,0 s. **STEP-Export gesamt 57 s statt 228 s, 24 540 Flächen statt 107 605, 65,0 MB statt 290,2 MB**, Volumen 139 044,1 mm³ (voll: 139 037,1; +0,005 %).

**Offen / [A]:** Die Suche nach der Reduktion kostet 26 s bei 140 000 Dreiecken (7 Halbierungen je Dekimierung und Abweichungsmessung); weniger Schritte oder kleinere Stichprobe könnten sie kürzen, nicht gemessen. Die Abweichung ist an einer Stichprobe gemessen, nicht an jedem Punkt. Ein Bauteil, ein Lauf. Dünne Stege und scharfe Kanten unter 0,05 mm Abweichung ändern sich nicht merklich, an Bauteilen mit sehr dünnen Merkmalen nicht geprüft.

**Richtigkeit:** 2983 Tests grün, 1 übersprungen, ruff sauber.


## Stufe B (Machbarkeit): Ebenen und Zylinder im optimierten Netz (08.11.2026)

**Frage** (`docs/roadmap_v1.md`, 1.2): Wie viel der Oberfläche eines optimierten Netzes ist eben oder zylindrisch, also durch exakte CAD-Flächen ersetzbar? Spike `spikes/b_ebenen_zylinder.py`: Zusammenhangsgebiete aus Dreiecken mit kleinem Winkel zum Nachbarn, je Gebiet Ausgleichsebene beziehungsweise Zylinder (Achse aus den Normalen, Kreis in der Querebene) mit größter Knotenabweichung.

**Gemessen** (optimiertes Netz vor dem CAD-Einsetzen):

| Netz | Kriterium | Ebenen: Fläche / Dreiecke | Zylinder | bleibt Freiform |
|---|---|---|---|---|
| 0,8 mm, 139 974 Dreiecke | Winkel < 1 Grad, Abweichung ≤ 0,02 mm, ≥ 10 mm² | 9,1 % / 6,0 % (94 Gebiete) | 0 Gebiete | 94 % der Dreiecke |
| 0,8 mm | Winkel < 2 Grad, ≤ 0,08 mm, ≥ 4 mm² | 32,4 % / 28,0 % (380 Gebiete) | 0 | 72 % |
| 2 mm, 14 224 Dreiecke | streng | 21,1 % / 6,3 % (22 Gebiete) | 0 | 94 % |
| 2 mm | locker | 42,3 % / 30,6 % (339 Gebiete) | 1 (R 6,23 mm, 8 mm²) | 69 % |

**Folge:** Zylinder kommen in der Freiformoberfläche praktisch nicht vor (die Zonenwände und Bohrungen sind schon exakte Zylinder aus Stufe B2 bis B4). Ebenen sind groß, aber aus wenigen großen Dreiecken: strenge Auslegung ersetzt 6 % der Dreiecke (Flächenzahl im STEP 94 % des heutigen Wertes), lockere bis 28 bis 31 % mit Abweichungen bis 0,08 mm. Nach der Vereinfachung (Stufe A, 25 414 Dreiecke) ist der Gewinn noch kleiner. **Stufe B verkleinert die Datei also kaum.** Sie würde ebene Flächen exakt machen (Auswahl als Ebene im CAD, Bettfläche), ein Qualitäts- und kein Größengewinn.

**[A]:** zwei Netze eines Bauteils; die Schwellen sind nicht optimiert; die Zylindererkennung ist einfach (Normalen in einer Ebene, Kreis), RANSAC-Verfahren fänden mehr; die Wirkung auf die Dateigröße nach Stufe A nicht gemessen. **Entscheidung des Nutzers steht aus:** Stufe B zurückstellen und stattdessen 1.3 (Glättung einstellbar) und 1.4 (Zonen am echten Teil) vorziehen.


## Stufe B gebaut: Ebenen werden CAD-Flächen (08.11.2026)

**Entscheidung des Nutzers:** Stufe B bleibt, obwohl die Datei kaum kleiner wird: Dreiecke, die alle in einer Ebene liegen, zu **einer** CAD-Fläche zu machen ist für CAD sehr gut (auswählen, bemaßen, Skizzenebene). (Meine Empfehlung vom selben Tag, sie zurückzustellen, war auf die Dateigröße bezogen.) Zylinder werden nicht erkannt: gemessen praktisch keine in der Freiformoberfläche.

**Gebaut:** `postprocess/ebenen.py` (rein NumPy): `finde_ebenen` (Gebiete aus Dreiecken mit Nachbarwinkel unter 1 Grad und Knotenabweichung unter 0,02 mm von der Ausgleichsebene, mindestens 10 mm²), `projiziere_auf_ebenen` (Knoten exakt in die Ebene, an mehreren Ebenen auf Schnittgerade oder Schnittpunkt; Gebiete, die sich an einem Knoten nicht vertragen oder einen Knoten um mehr als 0,05 mm verschieben würden, bleiben Dreiecke), `randschleifen` (Rand außen zuerst, Löcher danach). In `cad_koerper.py`: `ebenen_fuer_koerper`, `facettierter_koerper(..., ebenen=)` (je Gebiet eine ebene Fläche mit Löchern, `ShapeFix_Face`), `exportiere_step(..., ebenen=True)` mit Rückfall (ohne Reparatur, mit Reparatur, ganz ohne Ebenen); CLI `export-step --keine-ebenen`. Tests `tests/test_ebenen.py` (14), `TestEbenenFlaechen` (5) in `tests/test_cad_koerper.py`.

**Gemessen am 0,8-mm-Ergebnis:**
- **Erster Versuch scheiterte:** 1 127 Gebiete mit im Median zwei Dreiecken (Flicken in Freiformflächen) und Projektionen, die einzelne Knoten um 35 bis 116 mm verschoben (fast parallele Ebenen an einem Knoten, 89 umgeklappte Dreiecke); der Körper war mit und ohne Reparatur ungültig, der Rückfall auf Dreiecke lieferte das gültige Ergebnis (189 s).
- **Zwei Änderungen:** Mindestfläche 10 statt 2 mm², Schranke 0,05 mm für die Verschiebung eines Knotens (Test: ohne Schranke wandert ein gemeinsamer Knoten zweier fast paralleler Flicken um 0,5 mm).
- **Danach:** 161 Gebiete mit 871 Dreiecken werden je eine ebene Fläche (0,9 s), facettierter Körper 12,1 s, Vereinigen und Schneiden 8,8 s, **Export 57 s**, 24 028 Flächen (vorher 24 540), 63,8 MB, Volumen 139 043,1 mm³, gültig im ersten Versuch. Auf dem vereinfachten Netz sind 22,4 % der Oberfläche (8 437 mm² in 253 Gebieten) eben, die größten 1 336, 824 und 272 mm²; ein Teil davon fällt beim Zonen-Abziehen und bei der Verträglichkeitsprüfung heraus.

**[A]:** ein Bauteil, ein Lauf; Schwellen (1 Grad, 0,02 mm, 10 mm², 0,05 mm) nicht optimiert; die Zahl der Flächen sinkt nur um 2 %, der Nutzen liegt in den großen ebenen Flächen für CAD, nicht in der Größe; ob das CAD-Programm des Nutzers die Flächen als Ebenen erkennt, nicht getestet (Nutzer prüft); Rückfall wurde im ersten Versuch am echten Netz ausgelöst und funktionierte.

**Richtigkeit:** 3002 Tests grün (nach Anpassung eines Tests an die neue Mindestfläche), 1 übersprungen, ruff sauber.


### Nachtrag Stufe B: nicht zusammengefasste Ebenen (08.11.2026)

**Anlass:** Der Nutzer öffnete `test1_08mm_ebenen.step` in Fusion: Zum Teil funktioniert, einige Flächen in derselben Ebene wurden nicht zusammengefasst.

**Befund (gemessen, vereinfachtes 0,8-mm-Netz, 22 230 Dreiecke):** Erkannt wurden 253 bis 304 Gebiete (23 bis 61 % der Fläche, je nach Toleranz), aber nach der Projektion blieben nur 152 Gebiete (12,7 bis 13,4 %). Von 304 Gebieten scheiterten 150 an einer zu großen Verschiebung eines Knotens und nur 7 an echter Unverträglichkeit; die Knoten mit zwei Ebenen unter 10 Grad (47 + 87 + 188 Knoten) stießen fast alle an die Schranke: Die Schnittgerade zweier fast paralleler Ebenen liegt weit weg (Verschiebung = Abstand / sin des Winkels). Es waren Teile derselben Fläche, die als getrennte Ebenen behandelt wurden, und die Regel „beide Gebiete fallen heraus" nahm auch die großen Flächen mit.

**Geändert:** (1) `finde_ebenen` fasst Gebiete, die sich berühren und deren Ebenen um weniger als 3 Grad gegeneinander geneigt sind (`EBENEN_GLEICH_WINKEL_GRAD`), zu **einer** Ebene zusammen, wenn eine gemeinsame Ausgleichsebene ihre Knoten innerhalb der Toleranz trifft; Gebiete derselben Ebene, die über Kanten zusammenhängen, werden ein Gebiet. (2) Bei einem Konflikt an einem Knoten fällt das **kleinste** Gebiet heraus statt aller. (3) Toleranz 0,05 statt 0,02 mm (so groß wie der Fehler der Vereinfachung), Schranke 0,1 statt 0,05 mm.

**Gemessen danach:** gültige Ebenen am vereinfachten Netz 19,7 % der Oberfläche bei Toleranz 0,02 mm (vorher 12,7 %) und **54,8 %** bei 0,05 mm / 0,1 mm (vorher 13,4 %); Export am 0,8-mm-Ergebnis: 183 Gebiete mit 1 710 Dreiecken werden je eine Fläche (vorher 161 mit 871), **60 s**, 23 299 Flächen, 62,3 MB, Volumen 139 120,9 mm³ (+0,06 % gegen den Export ohne Ebenen: Knoten wandern bis 0,1 mm), gültig im ersten Versuch. Die größte mögliche Abweichung gegenüber dem optimierten Netz ist damit etwa 0,05 mm (Vereinfachung) plus bis 0,1 mm (Projektion). Tests: 19 in `tests/test_ebenen.py`; 3007 insgesamt grün, 1 übersprungen, ruff sauber.

**[A]:** nicht jede ebene Fläche des Nutzers ist damit erfasst; Mindestfläche 10 mm², nur Gebiete mit Kantenzusammenhang über 1 Grad; ob die Flächen in Fusion als Ebenen erkannt werden, prüft der Nutzer an `test1_08mm_ebenen_v2.step`.

### Befund: Lager- und Kraftflächen im 0,8-mm-Ergebnis (08.11.2026)

Der Nutzer bemerkte, dass die Flächen der Kraft und der zwei kleinen Lagerbohrungen im STEP fehlen, und vermutet einen Fehler bei den Parametern im Optimierer. **Gemessen** (Abstand von Stichproben auf den Zylinderflächen zum fertigen Netz, Bohrungen aus `examples/.lauf_08.yaml`): Lager 1 und 2 (Bohrung 2,5 mm) liegen zu **38 %** im Netz (58 und 67 % innerhalb 0,5 mm, mittlerer Abstand 0,63 bis 0,76 mm), die Krafffläche (7,5 mm) zu 66 % (100 % innerhalb 0,5 mm). **Ursache:** `.lauf_08.yaml` hat nur **einen** geschützten Bereich (Quader bei x = 0); um die Bohrungen liegen keine geschützten Ringe (anders als `test1_kragarm.yaml` mit drei Ringen). Lager und Kraft sind Flächenauswahlen und legen nur Randbedingungen fest, sie schützen kein Material. Der Befund „Erreichbarkeit bestanden" im Bericht prüft nur, ob irgendein Knoten der Fläche vom gedruckten Teil erreicht wird, nicht wie viel der Fläche. **Vorschläge, Entscheidung des Nutzers:** (a) Ringe um Lager und Kraft in der Konfiguration anlegen (Offset an den Flächen); (b) Bericht um die **Deckung je Lager- und Kraftfläche** erweitern (Anteil der Fläche im Ergebnis, Warnung unter einer Schwelle); (c) prüfen, ob ein automatischer Schutz um Lager und Kraft (Wandung nach Mindestdicke) ins Konzept soll.


## P1: Bibliotheken und Projektdatei (08.11.2026)

**Gebaut** (Auftrag P1 aus `docs/archiv/vorschlag_projekt.md`; Nutzer: Projekt wie eine 3MF beim Drucker, Bibliotheken für Material, Maschine und Optimierung, Vergleich beim Öffnen, Ergebnisse daneben):
- `config/bibliothek.py`: je eine YAML-Datei je Eintrag für **Maschine** (`DruckerVorgaben` ohne Lage, mit Haken und Wandfeldern) und **Optimierung** (`Optimierungsvorgaben`: Voxelgröße, Ziel, Iterationsgrenze, Nachrechnung, Nachweis); Ordner im Benutzerverzeichnis (`%APPDATA%\\strukturoptimierer\\maschinen` und `optimierung`, `STRUKTUROPTIMIERER_BIBLIOTHEK` ändert die Wurzel); Namensprüfung (kein Ausbrechen aus dem Ordner, keine reservierten Windows-Namen), atomares Schreiben, Vergleich Projekt gegen Eintrag (`vergleiche_maschine`, `vergleiche_optimierung`). Material bleibt in `config/material.py`.
- `config/projektdatei.py`: Projektdatei `.sopt` (ZIP): `meta.yaml`, `projekt.yaml` (die vorhandene Konfiguration, Pfade nur nach `bauteil/`), `einstellungen/{material,maschine,optimierung}.yaml` (Werte + Name des Bibliothekseintrags), `bauteil/` (Bauteil und Markerdateien), optional `vorschau.png`. `packe_projekt` (auch Migration einer bestehenden Konfiguration), `lies_projekt`, `entpacke_projekt`, `oeffne_projekt` (Arbeitsordner mit Markerdatei, nur solche werden ersetzt), `vergleiche_projekt` (gleich, geändert, fehlt, ohne Namen), `hinweise_zum_vergleich`, `naechster_lauf` und `ergebnisordner` (`<Name>_ergebnisse/lauf_NNN`). Format-Version 1; eine neuere wird nicht still geöffnet.
- **Sicherheit:** Pfade im Archiv werden geprüft (kein `..`, keine absoluten Pfade, kein Laufwerk, kein Rückwärtsschrägstrich); entpackte Größe begrenzt (4 GB), beim Entpacken wird mitgezählt, nicht nur der Kopf geglaubt; atomares Schreiben (Fehler lässt die alte Datei heil, getestet).
- **Kommandozeile:** `projekt-anlegen KONFIGURATION [--ziel --name --maschine --optimierung --iterationen --kein-nachweis --keine-nachrechnung]`, `projekt-info DATEI`; jeder Befehl mit Konfiguration nimmt auch eine `.sopt` (`rechne`, `pruefe`, `fortsetze`): Sie wird entpackt, Abweichungen von den Bibliotheken werden gesagt (blockieren nicht, es gelten die Werte des Projekts), `rechne` legt den Lauf in `<Name>_ergebnisse/lauf_NNN` ab und nimmt Iterationsgrenze, Nachweis und Nachrechnung aus der Datei, soweit die Kommandozeile nichts anderes sagt; `fortsetze` nimmt den letzten Lauf.
- Tests: `tests/test_bibliothek.py` (32), `tests/test_projektdatei.py` (26), `tests/test_cli_projekt.py` (10).

**Das Projekt ist von den Dateien unabhängig:** Test `test_die_werte_kommen_aus_der_datei_nicht_aus_der_bibliothek`: Bauteil und Material werden gelöscht, das Projekt öffnet trotzdem und liefert dieselbe Konfiguration.

**Abweichung vom Vorschlag, [A] zu entscheiden:** Die Datei ist ein einfaches ZIP; die im Vorschlag genannte OPC-Struktur (`[Content_Types].xml`) ist nicht gebaut (kein Nutzen, solange kein fremdes Programm sie liest). Jeder Lauf kopiert noch **nicht** die benutzten Werte in seinen Ordner (kommt mit P4). Die Maschinenwerte stecken weiter inline in `projekt.yaml` (`druck:`), `einstellungen/maschine.yaml` trägt sie zusätzlich mit dem Namen für den Vergleich; wird in der Konfiguration ein Wert geändert, ohne `maschine.yaml` zu ändern, weicht die Datei in sich ab (das Fenster schreibt beides, P2).

**Nicht gebaut / offen:** Fenster (P2), Bibliotheken im Fenster, Bauteil ersetzen (P3), Läufe mit Kopie der Werte (P4), Wandfelder im Fenster (P5); Vorschaubild nur als Feld; Zip-Bomben sind nur über die Größe begrenzt (kein Verhältnis geprüft).

**Richtigkeit:** 3075 Tests grün, 1 übersprungen, ruff sauber.


## P2: Projekt im Fenster (08.11.2026)

**Gebaut** (Auftrag P2 aus `docs/archiv/vorschlag_projekt.md`):
- **Öffnen:** `Datei → Öffnen ...` nimmt `.sopt` und alte `.yaml`; eine Projektdatei wird in den Arbeitsordner entpackt, das Fenster arbeitet aus der entpackten Konfiguration (Bauteil und Material kommen aus der Datei). Abweichungen von den Bibliotheken werden in einem Hinweisfenster gesagt; es gelten die Werte des Projekts. Eine kaputte Datei wird gemeldet und ändert nichts.
- **Speichern (Strg+S):** im Projekt **ohne Dateidialog**, atomar (Hilfsdatei, dann umbenannt); eine unvollständige Aufgabe (zum Beispiel ohne Lager) wird nicht gespeichert, das Fenster sagt warum. **Speichern unter ...** (Strg+Umschalt+S) schreibt ein neues Projekt (`.sopt`) oder, auf Wunsch, eine alte Konfiguration (`.yaml`, mit der Warnung vor verlorenen Kommentaren) und arbeitet danach aus der gespeicherten Projektdatei weiter. Die Kommentar-Warnung entfällt beim Projekt.
- **Ungespeicherte Änderungen:** Stern im Titel (`Strukturoptimierer - Name*`); gesetzt von jeder Änderung, die die Voxelisierung veraltet (Voxelgröße, Maschinenwerte, Lage, Lasten, Markierungen) und von Reduktion und Zielmasse. Beim **Schließen** und beim **Öffnen eines anderen Projekts** fragt das Fenster: Speichern, Verwerfen, Abbrechen (nur bei sichtbarem Fenster; ein Speichern, das scheitert, hält das Fenster offen).
- **Zuletzt geöffnet:** Untermenü mit bis zu 8 Dateien (neueste zuerst, ohne Doppelte); eine fehlende Datei wird gemeldet und aus der Liste genommen. **Fenstergröße und Lage** werden beim Schließen gemerkt und beim Start wiederhergestellt.
- **Läufe im Projekt:** `Generieren` speichert geänderte Einstellungen vorher ins Projekt und rechnet in `<Name>_ergebnisse/lauf_NNN` (kein „überschreiben?" mehr); Iterationsgrenze, Nachweis und Nachrechnung kommen aus der Datei.
- Tests: `tests/test_ui_projekt.py` (24, Offscreen-Qt, Dialoge ersetzt).

**Abweichungen und [A]:** Die Wahl bei Abweichungen („Projektwerte behalten, Bibliothek übernehmen, als neuen Eintrag speichern") gibt es noch nicht; das Fenster sagt nur, es gelten die Projektwerte (P3). Maschine und Optimierung lassen sich im Fenster noch nicht benennen oder speichern; ein geöffnetes Projekt behält die Namen seiner Einträge, ein neues hat keine (P3). Die Iterationsgrenze, Nachrechnung und Nachweis sind im Fenster noch nicht einstellbar (bleiben, wie die Datei sie trägt). Die Frage beim Schließen ist nur mit Offscreen-Tests geprüft, nicht an einem echten Fenster von Hand.

**Richtigkeit:** 3099 Tests grün, 1 übersprungen, ruff sauber.


## P3: Bibliotheken im Fenster, Wahl bei Abweichungen, Bauteil ersetzen (08.11.2026)

**Gebaut** (Auftrag P3 aus `docs/archiv/vorschlag_projekt.md`):
- **Maschine:** Die Auswahl „Maschine" im Bereich Drucker zeigt die Einträge der Bibliothek (und die alten `printers/`-Profile); die Wahl setzt die Felder und den Namen im Projekt. „Maschine speichern ..." schreibt die Werte im Fenster als Eintrag (vorhandener Name erst nach Rückfrage, ungültiger Name wird gemeldet), „Maschine löschen" entfernt ihn nach Rückfrage.
- **Optimierung:** Auswahl „Einstellung" mit Speichern und Löschen (Voxelgröße, Ziel in Prozent, Iterationsgrenze, Nachrechnen, Nachweis); ein Ziel in Gramm oder Kilogramm lässt sich nach dem Übernehmen umrechnen. Neue Felder im Fenster: **Iterationsgrenze** (0 = Voreinstellung des Programms), **Nachrechnen bei überschrittener Festigkeit**, **Nachweis am fertigen Netz**; sie gehen in die Projektdatei und in den Lauf (vorher bei „Generieren" nicht einstellbar).
- **Wahl bei Abweichungen:** Beim Öffnen fragt das Fenster je abweichendem oder fehlendem Eintrag: Projektwerte behalten (Voreinstellung), Werte der Bibliothek übernehmen oder als Eintrag speichern (bei Abweichung unter neuem Vorschlagsnamen „Name (Projekt)", ein vorhandener Name nur nach Rückfrage; bei fehlendem Eintrag unter dem alten Namen). Gilt für Material, Maschine und Optimierung; das Material aus der Bibliothek wird ohne den Projektordner gesucht (der Schnappschuss im Projekt würde sonst gleichnamige Bibliothekswerte überdecken).
- **Bauteil ersetzen ...:** wählt ein neues STEP oder STL (bei STL die Einheit), kopiert es ins Projekt (`bauteil/`), baut die Aufgabe damit neu auf; Lasten und Bereiche bleiben. Passt die Aufgabe nicht mehr (der Aufbau meldet es), bleibt alles beim Alten und die kopierte Datei wird entfernt. Gespeichert wird nur das aktuelle Bauteil (das alte steckt danach nicht mehr in der Datei).
- Tests: `tests/test_ui_bibliothek.py` (22); Anpassung eines P2-Tests, der bei Abweichung nun die Wahl-Frage statt eines Hinweises erwartet.

**Richtigkeit:** 3121 Tests grün, 1 übersprungen, ruff sauber.

**[A], offen:** Umbenennen eines Eintrags gibt es nicht (Speichern unter neuem Namen und Löschen leisten es); Ziel in Masse wird erst nach „Übernehmen" in Prozent umgerechnet; die Wandzahl und Wandbreite einer Maschine bleiben im Fenster unsichtbar (P5: beim Wählen wird nur der Mindestdurchmesser gesetzt, beim Speichern entsteht ein Eintrag mit Mindestdurchmesser); die Dialoge sind nur mit Offscreen-Tests geprüft, nicht von Hand am echten Fenster; ein Absturz des Fensters während „Bauteil ersetzen" hinterlässt eine kopierte Datei im Arbeitsordner (wird beim nächsten Öffnen ersetzt).


## P4: Läufe im Projekt (08.11.2026)

**Gebaut** (Auftrag P4 aus `docs/archiv/vorschlag_projekt.md`):
- **Werte im Lauf:** Jeder Lauf aus einer Projektdatei bekommt `werte/` mit `material.yaml`, `maschine.yaml`, `optimierung.yaml` und `projekt_meta.yaml` (Kopie der Einstellungen in der Projektdatei zum Zeitpunkt des Laufs; `config/projektdatei.schreibe_laufwerte`). Die Konfiguration kopiert der Lauf schon vorher (`konfiguration.yaml`). Damit bleibt ein Lauf nachvollziehbar, auch wenn Projekt oder Bibliotheken sich später ändern (Test: Projektdatei gelöscht, die Kopie bleibt gleich). Aus der Kommandozeile (`rechne X.sopt`) und aus dem Fenster (`Generieren`).
- **Lauflisten:** `lies_laeufe` (Nummer, Urteil aus `status.json`, Datum, Ergebnis und Bericht vorhanden; fremde Ordner und kaputte Statusdateien werden übergangen); Kommandozeile `projekt-laeufe DATEI`; im Fenster **Datei → Läufe ...** (Dialog `ui/qt/laufdialog.py`): Liste mit Ergebnis öffnen (zeigt das Ergebnis des gewählten Laufs erneut, auch Ansicht „Optimierter Körper"), Bericht öffnen, Als STEP exportieren, Ordner zeigen; ein Lauf ohne `ergebnis.stl` hat keinen Ergebnisknopf, ohne `ergebnis_optimiert.stl` oder `export_info.json` keinen STEP-Knopf (ältere Läufe).
- **Archiv:** `packe_archiv` (Projektdatei und auf Wunsch alle oder bestimmte Läufe in ein ZIP, atomar), Kommandozeile `projekt-archiv DATEI [--ziel --ohne-ergebnisse]`, im Fenster **Datei → Als Archiv exportieren ...** (speichert geänderte Einstellungen vorher, fragt, ob die Ergebnisse mitkommen). Die Projektdatei selbst trägt Bauteil und Werte schon; das Archiv dient dem Weitergeben mit Ergebnissen.
- Tests: `tests/test_laeufe.py` (20), `tests/test_ui_laeufe.py` (12).

**Richtigkeit:** 3153 Tests grün, 1 übersprungen, ruff sauber.

**[A], offen:** Das Archiv packt synchron im Fenster (bei sehr großen Ergebnissen wartet das Fenster); die Lauflisten zeigen kein Gewicht oder keine Masse (steht im Bericht); ein Lauf kopiert die Werte erst **nach** seinem Ende, ein abgebrochener Lauf hat also kein `werte/`; die Läufe älterer Ordner `ergebnis` (ohne Projekt) bleiben, wie sie sind.

## P5: Wände im Fenster, Entwurf mit 2 x 0,45 mm (08.11.2026)

Auftrag des Nutzers: „Mache 2 Wände mit 0,45 mm". Umgesetzt als Felder **Wände je Seite** (ganze Zahl, mindestens 2) und **Wandbreite** im Druckerbereich; der kleinste Durchmesser folgt als 2 x Zahl x Breite (`mindestdicke_aus_wand`). Wer den Durchmesser selbst eintippt, gibt die Herkunft auf (`wandzahl`/`wandbreite_mm` None, wie in der Konfiguration vorgesehen). Der Entwurf beginnt mit 2 x 0,45 mm = 1,8 mm (`VORGABE_DRUCKER`, vorher 3,0 mm). Maschinenbibliothek und Projektdatei speichern die Wandangabe schon (`maschine_als_daten`); beim Öffnen füllt `_setze_wand` die Felder.

**Folge (gemessen am Test, nicht am Lauf):** Die Rechenuntergrenze 3 x Voxelkante gilt weiter, die größte Voxelkante des Entwurfs sinkt damit von 1,0 mm auf 0,6 mm; neue Entwürfe haben bei gleichem Bauteil mehr Elemente. Der Test zum flachen Teil (`test_entwurf`) nimmt deshalb ein 1,5-mm-Blech statt 5 mm.

**[A], offen:** Die Elementzahl und Rechenzeit eines großen Teils bei 0,6 mm Voxel sind nicht neu gemessen; der Speicherbegrenzer warnt vorher. Die Kachel „Mindestdicke" im Bericht zeigt die Herkunft (2 Wände x 0,45 mm) wie bisher.

## Ebenen: Rand abtragen und Berührungsknoten entschärfen (09.11.2026)

Anlass: Der Nutzer sah in Fusion große Dreiecksfächer, die in einer Ebene liegen und eine Fläche sein sollten. Gemessen an einem Lauf von „Test 1" (0,9 mm Voxel, vereinfacht auf 33.682 Dreiecke): Zwei Ursachen. (1) Ein ebenes Gebiet von 3941 mm² (274 Dreiecke) hing über Nachbarwinkel unter 1 Grad an einem sanft gekrümmten Saum und wich 0,055 mm von seiner Ausgleichsebene ab, 0,005 mm über der Toleranz; das ganze Gebiet fiel heraus. (2) Die größte Ebene (4704 mm², 416 Dreiecke) berührte sich an zwei Knoten und hatte keine einfache Randschleife.

Änderung (`postprocess/ebenen.py`, `cad_koerper.py`): `_beschneide` trägt den Rand ab, bis die Toleranz hält (nur wenn mindestens `EBENEN_REST_ANTEIL` = 0,5 der Fläche bleibt, damit gekrümmte Flächen keine Ebene bekommen); `entschaerfe` nimmt an Berührungsknoten den kleineren Fächer weg. Gemessen: Ebenenanteil der Oberfläche 14.410 auf 17.854 mm² (42 auf 52 %), Volumen des STEP unverändert (139.485 mm³); Lager- und Kraftbohrungen und die Ringe liegen als exakte Zylinder im STEP. Tests: 27 in `test_ebenen.py`, Suite 3174 grün, ruff sauber.

Ebenfalls neu: dünne Stellen in geschützten Zonen werden getrennt ausgewiesen (`Duennebefund.stellen_geschuetzt`, Zeile „dünn, aber geschützt"), gerechnet mit der festen Zone plus einer Voxelkante.

**[A], offen:** `EBENEN_REST_ANTEIL` und die eine Voxelkante Rand der geschützten Zone sind gewählt, nicht gemessen. Ob die Flächen am Punkt des Nutzers jetzt in Fusion eine Fläche sind, ist noch nicht bestätigt (`ergebnisse/step_probe/test1_09mm_ebenen_v3.step`). Die 31 Gebiete, die bei der Projektion herausfallen (Konflikt an Knoten), bleiben Dreiecke.

## Nachbearbeitung robuster (09.11.2026)

Gemessen: Ein Lauf von „Test 1" (richtung7, Polymaker ASA, 1,0 mm Voxel, 150 Iterationen, 56 min) brach in der Nachbearbeitung ab: „Das Netz ist nach dem Abschneiden an der Bettebene 0 mm nicht geschlossen", zuerst bei der Schwelle der Bisektion, dann auch bei 0,5; kein Ergebnis wurde geschrieben. Mit `fortsetze --iterationen 151` lief dasselbe Teil durch, und dieses Feld ging für 40 Schwellen von 0,05 bis 0,95. **Die Ursache am Originalfeld ist nicht nachgemessen** (das Feld der Iteration 150 liegt nur als Checkpoint vor).

Änderungen: `_unten_abschneiden` schließt kleine Löcher (`fill_holes`) vor der Prüfung; ein unheilbares Netz bleibt ein Fehler. `projekt.py` schreibt `dichtefeld.npz` **vor** der Nachbearbeitung. Tests in `test_postprocess_netz.py` und `test_laeufe.py`; Suite 3177 grün, ruff sauber.

Fehler beim Prüfen der Läufe: Ich habe zuerst mit einer alten Kopie der Projektdatei gerechnet (Lage „flach", ABS) statt der gespeicherten (richtung7, ASA); das Änderungsdatum der Datei war nicht geprüft. Lehre: vor einem Lauf aus einer Nutzerdatei Datum und Lage der Datei lesen.

**[A], offen:** Ob `fill_holes` den ursprünglichen Fehler behebt, ist nicht gezeigt; nur der nachgestellte Fall (Loch oberhalb der Bettebene) ist getestet.

## Ansichten: Original und Spannungsbild (09.11.2026)

Wunsch des Nutzers: Original, optimiertes Mesh (ohne Lager, Offset usw.), Bauteil mit wieder eingefügten STEP-Teilen, dazu das Spannungsbild am Original und am optimierten Teil. Drei Ansichten gab es (Entwurfsraum, Ergebnis, Optimierter Körper); neu sind **Original** (nur das Bauteil, massiv, ohne Markierungen) und **Spannung Original** / **Spannung optimiert**.

Spannungsbild (`strength/spannungsbild.py`): von Mises in MPa je Element, ohne Verformung, Hüllkurve über die Lastfälle, **eine gemeinsame Farbskala** (0 bis zum größeren Höchstwert). Original = voll gefüllter Entwurfsraum (leere Zonen bleiben leer), optimiert = binarisiert bei 0,5 mit geschützten Zonen als Material, beide am Voxelmodell mit `FEOperator` und `elementspannungen`. Der Lauf schreibt `spannungsbild.npz` (float32) in den Laufordner; scheitert die Berechnung, läuft er mit Warnung weiter. Die Werte kommen mit `werte_am_netz` auf die Netzknoten (Mittel der tragenden Elemente um den nächsten Gitterknoten). Tests: `test_spannungsbild.py` (17, darunter Handrechnungen für von Mises und den Zugblock), `test_ui_spannung.py`, `test_ui_fenster.py`, `test_laeufe.py`; Suite 3204 grün, ruff sauber. Gemessen an einem groben Lauf (2,0 mm, 25 Iterationen): Skala 0 bis 1,79 MPa bei 100 N; das Bild zeigt Spitzen an den Ringen um Lager und Kraft.

**[A], offen:** (1) Von Mises gilt für isotrope Werkstoffe, das Material ist orthotrop; das Bild ist eine Vergleichsspannung zum Ansehen, kein Festigkeitsurteil. (2) Voxelwerte: Spitzen an Kanten und Bohrungen sind bei grober Voxelkante nur grob getroffen; genauer wäre das Tetraedermodell des Nachweises (nicht gebaut, Nachweis nicht geeicht). (3) Rechenzeit und Speicher des Spannungsbildes bei 0,6 mm Voxel nicht gemessen (zwei Lösungen je Lastfall). (4) Die Ansicht „Original" und die Spannungsansichten sind nur offscreen getestet, nicht mit Fensteransicht des Nutzers.

## Darstellung: schattierter Körper, Zonen als Umrisse (09.11.2026)

Rückmeldung des Nutzers an den Ansichten „Ergebnis" und „Optimierter Körper": Der Körper wirkt „wie eine Wolke ohne 3D-View"; die Offset-Körper (Schutzzonen) gefallen nicht als gefüllte Voxel.

Gemessen am Bild: Eine einfarbige, glatte Fläche zeigt unter dem einfachen Licht keine Tiefe, weich schattierte Normalen allein ändern an einer ebenen Wand nichts. Hilfreich war erst die Kombination aus **Kanten** (Knicke und Ränder wie beim Bauteil) und **Eye-Dome-Lighting** (`_tiefe_und_kanten`); dazu Punktnormalen (`_koerper_schattiert`, Knickwinkel 40 Grad) und die Farbe Orange (`FARBE_ERGEBNIS`), heller gewählt, weil die Tiefenschattierung dunkel macht. Dieselbe Darstellung gilt für die Spannungsansichten.

Schutzzonen: `ui/zonenumriss.py` (reiner NumPy-Teil, `test_zonenumriss.py`) zeichnet einen Hohlzylinder als vier Kreise (innen/außen, Kopf/Boden) mit acht Längslinien je Radius, einen Quader als zwölf Kanten. Ist eine Zone nicht als Umriss zeichenbar, bleibt es für alle bei den Voxeln.

**[A], offen:** Die Werte (40 Grad, 48 Kreissegmente, 8 Längslinien, die Farbe) sind gewählt, nicht gemessen. Gesehen habe ich nur Offscreen-Bilder, nicht das Fenster des Nutzers; Eye-Dome-Lighting auf der Grafikkarte des Nutzers ist ungeprüft. Das allgemeine Design ist als Punkt 5 nach v1 vorgemerkt (`docs/roadmap_v1.md`, Abschnitt 7).

## Darstellung, zweite Runde (09.11.2026)

Rückmeldungen des Nutzers und was gemessen wurde:

- **Dreiecke traten hervor:** Die Kantenlinien vom Vormittag zeichneten am geglätteten Netz die Dreiecke nach; sie entfallen für Ergebnis und Spannung (Kanten bleiben nur am Original-Bauteil).
- **Kräfte „am Mesh":** Die Knotenpunkte von Lagern und Lastknoten liegen am Voxelgitter, nicht an der Oberfläche des geglätteten Teils. Im Ergebnis entfallen sie; gezeigt werden Umrisse der Auswahlen (Lager blau, Kraft rot, Zonen grün) und der Pfeil. Die Spitze des Pfeils saß nach dem größten Abstand der Lastknoten von ihrer Mitte (enthält die Bohrungslänge) weit vor dem Loch; sie sitzt jetzt am Rand der Bohrung auf der oberen Stirnseite (`_stirnseitenversatz`).
- **Entwurfsraum:** Zonen, Lager und Kräfte nur als Umriss (`ui/zonenumriss.py`: Hohlzylinder, Zylinderfläche, Quader), sonst Rückfall auf Voxel und Punkte.
- **„Optimierter Körper" entfällt** (dieselbe Ansicht wie „Ergebnis" für den Nutzer); `ergebnis_optimiert.stl` bleibt für den STEP-Export.
- **Eingefügte Zonenkörper dunkelgrau** im Ergebnis (`dreiecke_in_zonen`, Lage der Dreiecke, Toleranz 0,05 mm).
- **Spannung:** Skala senkrecht, ohne Tiefenschattierung (verschmierte den Text); die Ansicht „optimiert" nimmt `ergebnis.stl` mit den exakten Zylindern (Löcher rund statt eckig). **Gemessen:** pyvistas `subdivide_adaptive` ließ an einem geschlossenen Netz mit 83.210 Dreiecken 231.328 offene Kanten (Risse, im Bild weiße Punkte); ersetzt durch eine eigene, geschlossene Unterteilung (`ui/netzverfeinern.py`, Fläche und Volumen unverändert, getestet), Kantengrenze 2,5 Voxelkanten.

Tests: `test_zonenumriss.py`, `test_netzverfeinern.py`, `test_szene_pfeil.py`, geänderte Fenstertests; Suite 3230 grün, ruff sauber.

**[A], offen:** Die Werte (Kantengrenze 2,5, Toleranz 0,05 mm, 48 Kreissegmente, Farben) sind gewählt, nicht gemessen. Gesehen sind nur Offscreen-Bilder, nicht das Fenster des Nutzers. Ein Dreieck am Rand einer Zone kann falsch eingefärbt sein. Der Pfeil liegt nur bei länglichen Lastflächen (Bohrungen) auf der Stirnseite; für andere Flächen gilt weiter die Lage am Rand der Lastknoten in Kraftrichtung.

## Skala der Spannungsansichten als Qt-Element (09.11.2026)

Rückmeldung des Nutzers: Die Skala sei verschwommen; nach meiner ersten Änderung zusätzlich, ich hätte das 3D-Bild der Spannungsansicht verändert, das ihm gefiel. **Fehler von mir:** Ich hatte die Tiefenschattierung (Eye-Dome-Lighting) in den Spannungsansichten abgeschaltet, obwohl nur die Skala beanstandet war; sein gutes Bild kam gerade daher, dass die Tiefenschattierung der Ansicht „Ergebnis" beim Wechsel am Plotter hängen blieb (`clear()` schaltet sie nicht ab, gemessen). Wiederhergestellt: Ergebnis und Spannung haben sie, Entwurf und Original nicht.

Gemessen: Die Nachbearbeitung läuft über das ganze Bild und gibt der Schrift der VTK-Skala einen Schatten; eine zweite Renderebene (Layer 1) mit der Skala ließ sie mit der Tiefenschattierung ganz verschwinden. Mein erster Test verglich zwei Bilder, die beide die Tiefenschattierung hatten, und prüfte deshalb nichts. Lösung: `ui/qt/farbskala.py` zeichnet die Skala als Qt-Element **neben** dem 3D-Bild (Systemschrift, Windows-Skalierung), sichtbar nur in den Spannungsansichten; `zeichne_spannung` gibt den Höchstwert zurück (`skala_max`) und zeichnet keine VTK-Skala. Tests: `test_farbskala.py`, `test_szene_pfeil.py`, `test_ui_spannung.py`; Suite 3244 grün, ruff sauber.

**[A], offen:** Zahlen und Schrift der Skala sind im Offscreen-Test (keine Schriften, Kästchen) nicht geprüft; Verlauf, Marken und Lage sind getestet. Ob sie in der Oberfläche des Nutzers scharf ist, ist noch nicht bestätigt.

Neu vorgemerkt: Knopf „kleinstmögliche Masse" nach v1 (`docs/roadmap_v1.md`, Abschnitt 7 Punkt 6).

## Drei Punkte nach der Darstellung (09.11.2026)

1. **Letztes Ergebnis beim Öffnen** (`_zeige_letztes_ergebnis`): Ein Projekt mit Lauf zeigt das Ergebnis des letzten Laufs mit `ergebnis.stl`. Scheitert das Zeigen, bleibt das Projekt offen. **Fehler beim ersten Wurf, von der Suite gefunden:** Ich setzte `_geaendert` danach auf „nicht geändert" zurück und löschte damit die Wahl bei Abweichungen zur Bibliothek („Werte der Bibliothek übernehmen" macht das Projekt geändert). Jetzt wird der Zustand vorher gemerkt und wiederhergestellt; Regressionstest in `test_ui_laeufe.py`.
2. **Voxelschieber bis 2,0 mm** (Entscheidung des Nutzers, Abweichung vom Konzept, das die Drittelregel als Warnung führt): Der Schieber geht immer bis `VOXEL_MAX_MM` = 2,0 mm; über `d_min / 3` zeigt das Fenster den Hinweis (`vorgabenwarnungen`), unter dem Schieber steht „empfohlen höchstens ...". Die Rechnung hebt die Mindestdicke weiter auf 3 x Voxelkante an. Gefunden: Das Warnfeld wurde beim Bewegen des Schiebers nicht aktualisiert; behoben (`_voxel_geaendert` ruft `_zeige_warnungen`).
3. **Abdeckung von Lager und Kraft im Bericht** (`postprocess/abdeckung.py`, Abschnitt „Lager und Kräfte im Ergebnis"): Anteil der Angriffsknoten jeder Fläche, die im fertigen Teil (Voxelmodell, Dichte über 0,5 oder geschützt) an Material hängen. Unter 90 % steht „die Fläche liegt zum Teil frei" und eine Warnung; nur Anzeige, kein automatischer Ring. Am Ergebnis von „Test 1" (1,0 mm, richtung7): Lager 1, Lager 3 und Kraft zu 100 % (die Ringe sind geschützt).

Tests: `test_abdeckung.py` (10), `test_report.py`, `test_ui_wandfelder.py`, `test_ui_laeufe.py`; Suite 3267 grün, ruff sauber.

**[A], offen:** Die Grenze 90 % ist gewählt, nicht gemessen. Die Abdeckung wertet das Voxelmodell, nicht das geglättete Netz (dafür gibt es „Lager und Kräfte am Netz"). Ein Fall mit freigelegter Fläche ist nur nachgestellt (Test), nicht an einem echten Lauf gesehen.

## Glättung einstellbar (Roadmap 1.3, 09.11.2026)

Die Zahl der Taubin-Schritte steht jetzt in `experte.glaettungsschritte` der Konfiguration (ganze Zahl 0 bis 50, fehlt sie: 10 wie bisher), wird im Fenster unter „Optimierung" als **Glättung (Schritte)** gezeigt und geändert und geht in `fertiges_netz(glaettungsschritte=...)`. Der Bericht nennt die Zahl und ob es die Voreinstellung war („Glättungsschritte (Taubin)" bei den internen Konstanten). Über 10 Schritten steht im Fenster der Hinweis, dass stärkere Glättung dünne Stege dünner macht und Kanten verschiebt. Die Angabe wandert mit der Konfiguration ins Projekt (`.sopt`); die Optimierungsbibliothek kennt sie noch nicht (offen).

Gemessen am Ergebnis von „Test 1" (Dichtefeld, Schwelle 0,4781): 0 / 10 / 30 Schritte geben 140.522 / 140.470 / 140.426 mm³ (0,07 % Unterschied) bei 86.500 / 87.180 / 87.110 Dreiecken. Im Bild zeigt 0 Schritte Treppenstufen und achteckige Bohrungen; 30 Schritte glatte Flächen, aber abgerundete Kanten.

Die Wahl der **Art** der Glättung (keine, Taubin, NX-/Solid-Edge-artig mit NURBS) kommt nach v1 mit Stufe C (`docs/roadmap_v1.md`, Abschnitt 7 Punkt 2). „Keine" ist schon über 0 Schritte möglich.

Tests: `test_glaettung_einstellbar.py` (19); Suite 3286 grün, ruff sauber.

**[A], offen:** Die Obergrenze 50 ist gewählt, nicht gemessen. Der STEP-Export nimmt das beim Lauf geglättete Netz; ein nachträgliches Umglätten gibt es nicht.

## Kleinigkeiten und Prüfungen am echten Teil (09.11.2026)

**1.4 Zonen am echten Teil.** In „Test 1" (Bauraum x 0 bis 150, y 0 bis 25, z 0 bis 75 mm) wurden ein Quader und ein Hohlzylinder eingesetzt, die über die Außenfläche bei x = 0 hinausragen (Lauf bei 2 mm, 25 Iterationen, STEP-Export 37 s). Gemessen: Die exakten Körper haben das Volumen des Anteils im Bauteil (900 mm³ und 824,7 mm³, von Hand gerechnet 6 x 15 x 10 und pi/2 x 21 x 25); die STEP ist gültig (BRepCheck), ihre Box beginnt bei x = -0,0, nichts ragt über das Original hinaus; die beiden frei stehenden Zonen sind eigene Körper (985,6 und 985,5 mm³, mit Voxelrand), und der Lauf meldet „3 lose Teile". Kein Fehler.

**Support aus und Druckausrichtung.** `rangfolge(..., support_aktiv=False)`: Der Stützbedarf bleibt als Auskunft in der Tabelle („Support aus"), entscheidet aber nicht mehr, auch nicht bei gleichem Zwischenschicht-Index; die Kurzrechnung reicht den Haken durch. Tests in `test_orientation.py`.

**Übersetzungen.** Der Lasten-Dialog hatte keinen festen deutschen Text ohne Übersetzung; in der Prüfansicht blieben fünf (plus die zweite Variante „die Druckbarkeit bindet") und sind jetzt im Katalog; `test_ui_pruefansicht.py` sichert es (feste Texte ohne Zahlen). Sätze mit Zahlen bleiben absichtlich deutsch.

**Nachweis am Netz bei 1 mm (anderer Befund als der gesuchte Einzelfall).** Am echten 1-mm-Ergebnis von „Test 1" (richtung7, ASA) entstand der Nachweis **gar nicht**: Die Vergröberung für den Nachweis (83.210 auf 22.213 Dreiecke) ließ ein degeneriertes Dreieck (drei Punkte auf einer Geraden) an einer 20 mm langen Zylinderkante zurück; danach hatte eine Kante vier Dreiecke, und die Dichtheitsprüfung für fTetWild lehnte die Haut ab. Gemessen: bei 73 % weniger Dreiecke drei kaputte Kanten, bei 60 % dicht; das unvergröberte Netz hatte 0 schlechte Kanten. Änderung (`validation/netz_vergroebern.py`): `_defekt` verlangt nach der Vergröberung dicht **und** ohne degenerierte Dreiecke (wie später `_lies_haut`); bei einem Defekt wird mit den Faktoren `ABSCHWAECHUNG` = 1,0 / 0,85 / 0,7 / 0,5 auf die Reduktion wiederholt, hält keiner, gilt das unveränderte Netz; `VergroebertesNetz.hinweis` und der Bericht nennen es. Danach lief der Nachweis durch: 31.362 Dreiecke, Volumen unverändert, 192.913 Tetraeder, 873.111 Freiheitsgrade, iterativer Löser 94 Iterationen (Restresiduum 9,7e-09), 870 s, Auslastung am Netz 0,0372, Nachgiebigkeit 7,855 N*mm (ohne Vergleichswert gerechnet).

**[A], offen:** Die Faktoren der Abschwächung sind gewählt, nicht gemessen. Ob der frühere einzelne Fehlschlag des iterativen Lösers bei 1 mm dieselbe Ursache hatte, ist nicht gezeigt (keine Datei dazu). Der Nachweis ist weiter nicht geeicht. Die Zonenprüfung (1.4) ist an einem Bauteil mit zwei Zonen gemacht.

Tests: `test_netz_vergroebern.py` (7 neue), `test_orientation.py`, `test_ui_pruefansicht.py`; Suite 3297 grün, ruff sauber.

### Durchsicht nach Projektdatei P1 bis P5, Darstellung, Spannungsbild, Glättung und Nachweis (09.11.2026)

**1. Analyse.** *Gemessen:* Beispielteile durchgerechnet (grob, mit Nachweis): „Winkel test" (1,5 mm, ABS) alle Schritte bestanden außer Mindestdicke (0,02 %, 8 Stellen); Kragarm hochkant mit Support aus (2 mm, PLA): Nachweis läuft, Netz aus 2 losen Teilen, Mindestdicke 3,56 % beanstandet. Auslastung Netz gegen Voxelmodell: „Test 1" 1,0 mm 0,03719 gegen 0,0372 (+0,0 %), „Winkel" 1,5 mm 0,1045 gegen 0,092 (+13,6 %), Kragarm 2,0 mm 0,044 gegen 0,0326 (+34,9 %). Sensitivität (`spikes/werkstoff_sensitivitaet.py`, +/-10 % je Wert, Elastizität der höchsten Auslastung): Kragarm hochkant Zt -0,97, Xt/Xc 0 bis -0,08, E3 +0,24, E1 -0,23; „Winkel" flach Xt+Xc gemeinsam -1,0 (einzeln je -0,525, weil das Maximumkriterium die jeweils andere Seite begrenzt), E1 +0,18, G13 -0,18, Zt/S 0. Das Spannungsbild kostet am Ende des 1-mm-Laufs von „Test 1" 45 s bei 56 min Laufzeit. Der CalculiX-Vergleich der FE-Rechnung stammt vom 02.11.2026 (3e-4 bis 7e-4); nicht geeicht ist die Auswertevorschrift, und die geht nur mit echten Proben.
*Angenommen und offen:* Voxel-gegen-Netz-Abweichung wächst mit der Voxelkante: drei Teile, drei Messpunkte, kein Beleg für einen Zusammenhang. Ursache der losen Teile bei Support aus nicht untersucht. Die Sensitivität gilt für ein Teil je Lage, nicht allgemein. Faktoren der Vergröberungs-Abschwächung, Obergrenze der Glättung (50), Abdeckungsgrenze (90 %), Toleranz der Zonenzuordnung (0,05 mm), Kantengrenze der Spannungsansicht (2,5 Voxelkanten) sind gewählt, nicht gemessen. Spitzenspeicher des Spannungsbilds bei 0,6 mm (1,4 Mio. Elemente) nicht gemessen.
*Frühere Befunde, die nicht mehr unbesehen gelten:* Abschnitt B1 „Optimierter Körper" (Ansicht entfällt, Verweis eingefügt); die Voxelgrenze d_min/3 am Schieber (jetzt Hinweis, keine Sperre); „Der Nachweis entstand bei 1 mm nicht" (Vergröberung öffnete das Netz, behoben); der Hinweis im Modul `netz_vergroebern`, die Vergröberung sei für fTetWild nicht nötig, gilt nur für ein Bauteil (jetzt dient das unveränderte Netz als Rückfall).
**2. Aufräumen.** Doppelte Herleitung zusammengeführt: `GLAETTUNGSSCHRITTE` in `postprocess/netz.py` ist jetzt `GLAETTUNG_STANDARD` aus `config/pruefung.py` (eine Stelle, Test hält es). Zweite, doppelte Schreibstelle des Dichtefelds in `projekt.py` entfernt (es wird jetzt vor der Nachbearbeitung geschrieben). Toter Code: nichts gefunden (`_unterteile`, `_skala_ueberlagern`, `ANSICHT_OPTIMIERT`, `_zonenauswahlen` sind weg). Konzept um fünf Zeilen ergänzt (Glättung, Spannungsansichten, Abdeckung, Voxelschieber, Vergröberung). `spikes/werkstoff_sensitivitaet.py` bleibt (Befund oben zitiert). Die 56 älteren Spikes und die Größe von `arbeitsstand.md` und `befunde.md` sind ein eigener Auftrag: erst Liste, dann Bestätigung des Nutzers.
**3. Optimierung.** Spannungsbild am Ende des 1-mm-Laufs: 45 s von 3.360 s (1,3 %), keine Änderung, weil nicht lohnend. Unterteilung der Spannungsansicht: 83.210 auf rund 400.000 Dreiecke in 1,3 s, keine Änderung.
**4. Richtigkeit.** pytest: 3300 bestanden, 1 übersprungen; ruff check und format über `src tests spikes`: sauber. Gezielte Durchsicht gegen Konzept und CLAUDE.md fand drei Dinge, die die Tests nicht sahen: (a) ein ungültiger Wert für `experte.glaettungsschritte` wurde im Fenster still durch die Voreinstellung ersetzt und stünde so beim Speichern in der Datei (jetzt Meldung im Protokoll, Test); (b) das Zeigen des letzten Ergebnisses beim Öffnen verschluckte Fehler (jetzt Meldung in der Statuszeile, Test); (c) das doppelte Schreiben des Dichtefelds. Die Abweichung „Voxelschieber bis 2,0 mm" von der Drittelregel als Sperre ist vom Nutzer entschieden und im Konzept als Hinweis geführt; sonst kein Widerspruch zu `docs/konzept.md`.

## Glättung in der Bibliothek und Spannungsansicht am Tetraedernetz (09.11.2026)

**Glättung in der Optimierungsbibliothek.** `Optimierungsvorgaben.glaettungsschritte` (`int | None`, `None` = Voreinstellung 10, geprüft über `lies_glaettungsschritte`, Bereich 0 bis 50) steht in `einstellungen/optimierung.yaml` und in den Bibliothekszeilen; ohne die Angabe lesen sich ältere Zeilen und Projekte weiter. `packe_projekt` nimmt die Zahl aus `experte.glaettungsschritte`; ein ungültiger Wert verhindert jetzt schon das Packen (vorher erst den Lauf). `vergleiche_optimierung` führt eine Zeile „Glättung" und behandelt fehlend wie 10, damit eine alte Zeile keine Abweichung zu einem Projekt mit den üblichen 10 Schritten meldet. Das Fenster speichert und wählt sie mit; bei der Übernahme beim Öffnen meldet es eine Änderung nur, wenn sich die Glättung wirklich ändert. Die Wahl einer Bibliothekszeile hatte `_aenderung()` schon.

**Spannungsansicht am Tetraedernetz.** `nachweis_am_netz(..., spannungsfeld=dict)` gibt `knoten`, `tetraeder` und `werte` (von Mises je Tetraeder, Hüllkurve über die Lastfälle) heraus; `projekt._schreibe_netzspannung` rechnet am Original (CAD-Geometrie im Druckkoordinatensystem, derselbe Weg: Lager, Lasten, Werkstoff, Kantenlänge) eine zweite Nachweisrechnung und legt beide Felder als `spannung_netz.npz` ab; scheitert das Original, bleibt das optimierte Feld mit Warnung. `strength/netzspannung.py` überträgt die Werte per inverse-Abstands-gewichtetem Mittel der vier nächsten Tetraedermitten auf die Punkte des feinen Ergebnisnetzes (runde Löcher). `zeichne_spannung(..., netzdatei=...)` nimmt die Netzwerte, wenn die Seite da ist, sonst die Voxelwerte; die Qt-Skala nennt die Quelle („Tetraedernetz"/„Voxelmodell").

**Gemessen** (Lauf „Winkel test", 1,5 mm, ABS, 40 Iterationen, Gesamtlauf 2 min 24 s): Original 30.244 Tetraeder, optimiert 27.349. Von Mises am Netz gegen Voxelmodell: Original Median 0,389 gegen 0,384, 99-%-Wert 1,214 gegen 1,192; optimiert Median 0,663 gegen 0,647, 99-%-Wert 1,659 gegen 1,572 MPa; **Höchstwerte** 3,676 gegen 2,250 (Original) und 4,755 gegen 2,635 MPa (optimiert); der 99,9-%-Wert des optimierten Teils liegt bei 2,324 MPa. Deshalb reicht die Farbskala bis zum 99,9-%-Wert des Volumens (`SKALA_QUANTIL`), die Spitze steht als Zahl in der Skala, im Bild sättigt sie. Am Kragbalken (60 x 10 x 10 mm, 100 N) stimmt die Biegespannung nahe der Einspannung in der Größenordnung mit der Handrechnung (36 MPa an der Einspannung; Netzwerte dort 10 bis 60 MPa; Test).

**Fehler beim Bauen, von den Tests gefunden:** (1) `tempfile` fehlte in `projekt.py`, das Ablegen scheiterte leise (der Test sah es); (2) Der Testkörper erreicht nach drei Iterationen die Kraftfläche nicht, der echte Nachweis läuft dort nicht; der Laufweg ist deshalb mit einem Ersatz für den Nachweis getestet, die echte Rechnung an einem Balken (`TestImNachweis`).

**[A], offen:** `SKALA_QUANTIL` = 0,999 und `NAECHSTE_TETRAEDER` = 4 sind gewählt, nicht gemessen. Die zweite Nachweisrechnung (Original) verdoppelt die Zeit des Nachweises; bei 1 mm Voxel bei „Test 1" etwa +15 Minuten bei 56 Minuten Laufzeit (nicht gemessen, nur aus dem Nachweis von 870 s geschätzt). Spitzen an Lasteinleitung und Lagern bleiben Randeffekte der Randbedingungen. Von Mises ist bei orthotropem Material keine Festigkeitsaussage. Die Ansicht „Original" zeigt bei fehlendem Netzfeld weiter die Voxelwerte.


## Profilmessung einer Iteration (11.11.2026)

Anlass: Der Nutzer fragte, ob Mehrkern und Grafikkarte (OpenCL) wie bei Diotopo bei uns nutzbar wären. Regel: zuerst
messen. Messung mit `cProfile` (`-m cProfile -m strukturoptimierer rechne ...`).

**Aufbau.** `examples/test1_kragarm.yaml` (Test 1, Voxel 2 mm, PLA), 78 × 40 × 15 = 46 800 Elemente, 154 146 freie
Freiheitsgrade, 10 Iterationen (`--iterationen 10 --kein-nachweis --keine-nachrechnung`). Rechner: Ryzen 5 3600
(6 Kerne, 12 Threads), 24 GB, Radeon RX 5700. Die Zeiten enthalten den Mehraufwand des Profilers.

**Gemessen.**

- **Optimierungsschleife:** 20,1 s für 10 Iterationen, **1,9 s je Iteration** (erste 2,2 s, dann 1,8 bis 2,1 s), das
  sind etwa 41 µs je Element und Iteration. Zum Vergleich dasselbe in einer fremden Software (Diotopo 1.0, nur
  CPU, Kragbalken, 34 560 Elemente): 1,06 s je Iteration, 31 µs je Element. Die Aufgaben sind nicht gleich (unser
  Lauf enthält Festigkeitsterm, Druckregeln, Anisotropie), die Größenordnung aber ja.
- **Anteil in der Schleife** (11 Auswertungen, 19,4 s): Zustandsrechnung (FE-Lösung) 12,8 s (66 %),
  Festigkeitsterm 3,2 s (17 %), der Rest (Filter, Projektion, Druckregeln) 3,4 s (17 %).
- **Matrix-Vektor-Produkt auf 4 Threads** (`fem/parallel.py`): 13,9 s kumuliert im ganzen Lauf, bekannt
  bandbreitenbegrenzt (Arbeitsstand: 1,8-fach).
- **Aufbau des Mehrgitters je Lösung** (`faktorisieren`, `baue_hierarchie`, Galerkin-Grobmatrizen): 10,7 s
  in 15 Aufrufen (0,7 s je Aufruf), einkernig. Das ist der größte Einzelposten der Schleife, den man
  prüfen sollte (Wiederverwendung der Hierarchie über mehrere Iterationen). **Nicht gemessen:** ob das
  die Konvergenz verschlechtert.

**Auffällig (kein Teil der Schleife).** Von 11 Minuten Gesamtlaufzeit entfielen **547 s auf den Rückfall des
AMG-Lösers** in der Spannungsansicht (`mehrgitter.py::_rueckfall`, danach direktes Lösen): Nach 10 Iterationen
bestand das Bauteil aus 2 losen Teilen, das System war singulär ("Residuum 3,5e-3 nach 2000 Iterationen"). Ein
Lauf, der nach 10 Iterationen abgebrochen ist, ist kein Normalfall; der Befund zeigt aber, dass eine
Zusammenhangsprüfung vor dem Lösen (Diotopo hat sie: "Checking supports on the solid part") den Rückfall sparen
würde. **Offen, nicht untersucht:** ob das bei einem ausgerechneten Lauf vorkommt.
Außerdem 23 s für das Einlesen des STEP-Körpers für die exakten Zonen (`cad_koerper.lies_step_koerper`, ein Aufruf in
`projekt.py`) und weitere 23 s für `cad_koerper.volumen` (Volumen des Schnitts aus Zone und CAD-Körper, Boolesche
Operation in OpenCASCADE), 49 s Brückenprüfung, 5,7 s Nichtnullmuster. **Berichtigung:** Eine frühere Fassung dieses
Abschnitts sprach von zweimaligem Einlesen; das stimmt nicht, der zweite Posten ist die Volumenberechnung. Die
Zuordnung stammt aus dem Profil; bei C-Aufrufen und Threads ist die Zeit nicht sicher einer Funktion zugeordnet.

**Schlussfolgerung.**

- **Mehrkern:** Der Kern der Schleife ist schon nahe an Diotopo. Das Produkt läuft bereits auf 4 Threads, und
  mehr bringt nach früherer Messung nichts (Bandbreite). Der größte noch einkernige Posten ist der Aufbau des
  Mehrgitters (0,7 s je Lösung), nicht das Produkt.
- **Grafikkarte:** Der Gewinn hängt am Glätter und den Mehrgitter-Vektoren auf der Karte und ist unter 8 GB
  Kartenspeicher begrenzt (Test 1 bei 1 mm: 23 GB). Nicht gemessen, kein Prototyp; würde `pyopencl`
  verlangen (neue Abhängigkeit, Lizenzprüfung und Rückfrage). **Nicht empfohlen, solange die Schleife bei
  rund 2 s je Iteration und 47 000 Elementen liegt.**
- **Annahmen [A]:** Die Aussage über die Wiederverwendung der Hierarchie ist ungemessen. Die Aussage über die
  Grafikkarte ist eine Einschätzung ohne Messung.

## Zusammenhangsprüfung vor dem Lösen (11.11.2026)

**Geändert.** Neu `strength/zusammenhang.py` (`tragende_elemente`, `kraefte_auf_losem_material`): Material, das über gemeinsame
Knoten (auch nur Kante oder Ecke, 26er-Nachbarschaft auf dem Elementgitter mit `scipy.ndimage.label`) nicht mit einem
Lagerknoten zusammenhängt, trägt nichts und entfällt **vor dem Lösen** in `pruefe_festigkeit` und `spannungsbild`. Last an
losem Material wird gemeldet (Festigkeitsprüfung `RuntimeError`, Spannungsbild `ValueError` → Warnung); Last im Leeren wirkt
wie bisher. `Festigkeitspruefung.lose_elemente` zählt die entfallenen Elemente.

**Gemessen** (derselbe Lauf wie in der Profilmessung: `examples/test1_kragarm.yaml`, 46 800 Elemente, 10 Iterationen,
`--kein-nachweis --keine-nachrechnung`, cProfile):

| | Gesamtlauf | Rückfall des AMG-Lösers | Schleife (10 Iterationen) |
| --- | --- | --- | --- |
| vorher | 10 min 59 s | 547 s | 20,1 s |
| nachher | 1 min 34 s | entfällt | 18,8 s |

Das Urteil bleibt "unvollständig", aber mit der Meldung "Lastfall 1 greift an einem losen Teil an, das nicht am Lager hängt"
statt nach neun Minuten mit einer unbrauchbaren Zahl.

**Einschränkungen [A].** Gemessen ist nur dieser eine Fall: ein nach 10 Iterationen abgebrochener Lauf, dessen Ergebnis aus
zwei losen Teilen bestand. Wie oft das bei ausgerechneten Läufen vorkommt, ist nicht untersucht. Der Test
`test_ohne_festigkeitsbedingung_bleibt_g_leer` rechnet jetzt 30 statt 15 Iterationen: Nach 15 zerfiel das dortige Bauteil
(32 Elemente Material, 25 am Lager), die frühere Prüfung rechnete dafür eine Zahl ohne Aussage aus.

## Mehrgitter-Hierarchie über mehrere Iterationen wiederverwenden: gemessen, nicht gebaut (11.11.2026)

**Frage.** Der Aufbau der Mehrgitter-Hierarchie kostete in der Profilmessung 0,7 s je Lösung (einkernig) und war der größte
einkernige Posten der Schleife. Kann man sie über mehrere Iterationen behalten und nur die feinste Matrix tauschen?

**Messung** (`spikes/archiv/hierarchie_wiederverwenden.py`): Test 1 (46 800 Elemente, 155 472 Freiheitsgrade), die echte
Optimierung über 15 Iterationen, danach je Iteration die Hierarchie der Iteration i−k als Vorkonditionierer für die Matrix der
Iteration i, gegen eine frisch gebaute. Toleranz 1e-4 (Suchtoleranz).

| k (Iterationen alt) | CG-Schritte (frisch) | Lösezeit (frisch) | Rückfall auf AMG |
| --- | --- | --- | --- |
| 0 (frisch) | 10,3 | 0,61 s, Aufbau 0,61 s | nie |
| 1 | 15,3 (10,3) | 0,91 s (0,61 s) | 0 von 14 |
| 2 | 22,0 (10,4) | 1,30 s (0,62 s) | 0 von 13 |
| 3 | 32,5 (10,5) | 1,91 s (0,63 s) | 0 von 12 |
| 5 | 47,0 (10,6) | 2,75 s (0,63 s) | 0 von 10 |

**Befund.** Die Konvergenz verschlechtert sich schon bei k = 1 um etwa die Hälfte (10 → 15 Schritte) und wächst mit dem Alter
etwa linear. Jede Lösung mit veralteter Hierarchie kostet bei k = 1 etwa 0,30 s mehr; der gesparte Aufbau beträgt 0,61 s. Je
Faktorisierung folgen in der Schleife mindestens zwei Lösungen (Zustand und Adjungierte, zusammen etwa 13 CG-Schritte), also
+0,6 s gegen −0,61 s: **kein Gewinn bei k = 1, Verlust ab k = 2.** Die Hierarchie bricht dabei nie ab (kein Rückfall).

**Entscheidung.** Nicht gebaut. Der Aufbau (0,6 s) ist teurer als der Gewinn durch die gesparten Schritte erst bei einer Hierarchie,
die kaum veraltet; die Dichte ändert sich je Iteration zu stark (Änderung der Entwurfsvariablen in den ersten Iterationen
0,19 und 0,20, siehe `verlauf.jsonl`).

**Einschränkungen [A].** Gemessen an einem Bauteil und den ersten 15 Iterationen (kräftige Änderungen); in späten Iterationen
mit kleiner Änderung könnte k = 1 besser abschneiden. Nicht gemessen: Wiederverwendung nur der Prolongationen und Aufbau der
Galerkin-Matrizen ohne Lanczos-Schätzung (der Aufbau teilt sich in Galerkin und Eigenwertschätzung).


### Durchsicht nach Lager-Richtungen, Federlager, Symmetrie und Fliehkraft (12.11.2026)

Gemeint sind die Commits `affd993` (Lager mit wählbaren Richtungen), `8558962` (Federlager), `8333689` und `99765d4`
(Symmetrie, Kern und drei Knöpfe im 3D-Fenster) und `eaf98dc` (Fliehkraft, v2-Liste).

**1. Analyse.**
*Gemessen:*
- Laufzeit, Test 1 bei 2 mm (46 800 Elemente), 10 Iterationen, alter Stand `1be8ff7` (09.11.) gegen jetzt, je zweimal im Wechsel:
  2,14 s und 2,18 s gegen 2,16 s und 2,17 s je Iteration; Aufbau 2,25 und 2,07 s gegen 1,96 und 1,92 s. Nachgiebigkeit in beiden
  Ständen 5,68247, die Rechnung ist unverändert.
- Aufwand der neuen Funktionen (derselbe Fall, ein Lauf je Variante, danach Wiederholung): ohne 2,08 s (erster Lauf) und 1,81 s
  (Wiederholung); mit Federlager 1,80 s und 1,79 s; mit Symmetrie 1,87 s. Der erste Lauf eines Prozesses ist etwa 15 % langsamer als
  die Wiederholung (Anlauf), das erklärt die Reihenfolge der ersten Messung. Ein Mehraufwand der Features ist nicht erkennbar.
- Federlager am Netz: Bei einer Feder von 10 N/mm gegen einen Block von etwa 1e8 N/mm konvergiert der iterative Löser (CG mit AMG)
  nicht (500 Schritte, Residuum 3,26); der direkte Löser rechnet es. Mit 100 N/mm gegen 7e5 N/mm konvergieren beide.
- Symmetrie: Ohne Schutz der Spiegelbilder der Lastelemente vor dem Überhangfilter wich im Lauftest ein einzelnes Lastelement von
  der Symmetrie ab (0,4371 gegen 0,9889); seit dem Schutz der Spiegelbilder ist der Entwurf symmetrisch (Toleranz 1e-6).
- Fliehkraft: Ein Würfel von 10 mm Kante, 50 mm von der Achse, 3000 U/min und Dichte 1,24e-9 t/mm³ ergibt 6,12 N (Test, gerechnet
  und aus der Last abgelesen). Voxel- und Netzlast haben dieselbe Resultierende und dasselbe Moment (Test, relativ 1e-9).
- Mit einem Federlager von 500 N/mm am freien Ende sinkt die Nachgiebigkeit von 5,6825 auf 4,2231 (10 Iterationen, Test 1).
  Mit Symmetrieebene in der Mitte steigt sie von 5,6825 auf 5,7355 (+0,9 %, nur 10 Iterationen, nicht konvergiert).

*Angenommen und offen [A]:*
- Federlager: Voxelmodell (gleich verteilt auf die Knoten) und Netz (Flächenfeder, Integral über die Randfacetten) sind zwei
  Diskretisierungen derselben Feder. Wie weit sie bei Verfeinerung auseinanderliegen, ist nicht gemessen.
- Symmetrie: Eine Ebene zwischen zwei Gitterebenen wird bis zu einer Viertel-Voxelkante verschoben. Der Einfluss auf Form und
  Nachgiebigkeit ist nicht gemessen. Drehungen am Lager werden nicht geprüft; es wird nur geprüft, dass jede Verschiebungsrichtung
  irgendwo gestützt ist.
- Fliehkraft und Schwerkraft: Das Voxelmodell nimmt den vollen Entwurfsraum als feste Last (Näherung). Wie stark das die Last des
  fertigen Teils überschätzt, ist nicht gemessen; der Nachweis am Netz rechnet mit dem tatsächlichen Teil.
- Eine Ebene durch eine Linie mit beliebigem Winkel liegt meist schräg; das erkennt der Aufbau erst beim Laden (Meldung), die
  Oberfläche warnt beim Anlegen noch nicht.
- Die Messungen oben gelten für ein Bauteil bei 2 mm und 10 Iterationen. Späte Phase und 1 mm sind nicht neu gemessen.

*Frühere Befunde, die nicht mehr unbesehen gelten:*
- Annahme „Lagerung starr, alle drei Richtungen" (Bericht, `report/annahmen.py`): gilt nur noch als Standard; Richtungen sind wählbar
  und ein Federlager gibt nach. Text angepasst; die 36 % bleiben die Messung am starren Lager.
- Konzept, Abschnitt Lastarten: „Eigengewicht ist weiterhin nicht gebaut" stand seit der Schwerkraft falsch da. Gestrichen.
- Konzept, „Lager: Alle drei Freiheitsgrade …": ersetzt durch den Absatz mit Richtungen, Federlager, Symmetrie (die Änderung am Konzept
  war vom Nutzer beauftragt, 11.11.2026).

**2. Aufräumen.**
- Gefunden und behoben: Federlager wurden an fünf Stellen übersehen, die nur Lager und Kräfte kannten. Jede Stelle hat jetzt einen
  Test (`tests/test_federn_ueberall.py`, vorher rot):
  `ui/entwurf.py` (`was_fehlt`: ein Bauteil nur an Federn galt als „ohne Lager", die Oberfläche lehnte es ab),
  `validation/am_netz.py` (Ausnahmezone am Netz: Spannungen an der Feder wurden bewertet, am Lager nicht; Erreichbarkeit der Feder),
  `projekt.py` und `report/ausgabe.py` (Markerdateien einer Feder fehlten im Hash der Checkpoint-Kennung und beim Kopieren in den
  Ergebnisordner). Dazu `projekt.py`, Abdeckung der Flächen im Ergebnis (Feder dabei, ohne eigenen Test).
- Gefunden und behoben: Die Kurzrechnung der Ausrichtung (`manufacturing/orientation.py`) brach ab, sobald sich eine Lage mit den
  Eingaben nicht aufbauen ließ (Symmetrieebene senkrecht zur Druckrichtung bei aktivem Überhangfilter). Jetzt wird die Lage mit
  Grund übersprungen; bleibt weniger als zwei, bricht die Kurzrechnung mit dem ersten Grund ab, ohne still zu wählen. Im Konzept
  (Zusatzfunktion, Schritt 2) ergänzt. Tests: `TestEineLageDieSichNichtAufbauenLaesst`.
- Toter Code entfernt: `bauraummitte` (Mitte des Bauraums je Achse; kein Aufrufer, nicht verlangt) samt Tests und Konzeptsatz.
- Nicht entfernt: `FEOperator.federkraefte` (nur im Test; ergänzt `reaktionskraefte` für die Gleichgewichtsprobe mit Federn).
- Der Vergleichsstand (Worktree `../so_alt`) ist wieder entfernt. Unversionierte Dateien in `examples/` (`.lauf_08.yaml`, `Test 1 V1.sopt`,
  `Winkel test.STEP`, `Winkel_lastflaeche.stl`, `winkel_test.yaml`) stammen nicht aus diesen Arbeiten und blieben unberührt.
- **Wartet auf Freigabe:** Im Ordner `ergebnisse/` (nicht versioniert) liegen unreferenzierte Einträge (Stand der Bestandsaufnahme: 87 von
  89, 235 MB); nichts davon ist gelöscht.

**3. Optimierung.** Keine. Gemessen wurde nur der Mehraufwand der neuen Funktionen (siehe oben); er liegt im Rauschen, also gab es
nichts zu verbessern.

**4. Richtigkeit.** pytest: 3760 bestanden, 1 übersprungen (`tests/test_pardiso_nachweis.py`: `pypardiso` ist in dieser Umgebung nicht installiert, siehe die Notiz zu den
Umgebungen; `tests/test_occ_step.py` läuft hier und besteht mit 16); `ruff check` und `ruff format --check` über `src tests spikes`: sauber.
Durchsicht gegen das Konzept: Lager (Richtungen, Abstützungsprüfung), Federlager (K + D, Ableitung der Nachgiebigkeit unverändert,
Galerkin-Anteil P^T D P je Grobstufe, Flächenfeder am Netz), Symmetrie (lineare Projektion, Volumen erhalten, Ableitung (g + P g)/2 mit
Gradiententest) und Fliehkraft (ρ ω² r, konsistente Verteilung, Resultierende gegen Analytik) stimmen mit dem Konzept überein. Die
Konventionen (Druckkoordinatensystem, Einheiten mm/t/s/N/MPa, Voigt) sind eingehalten. Offene Konzeptfragen aus dieser Arbeit: keine;
die geänderten Absätze sind im Konzept eingetragen. Nicht gebaut, in `docs/v2.md` vermerkt: Bolzenlager, erzwungene Verschiebung,
Eigenfrequenz, Temperatur, Schraubenvorspannung, Beulen, Kontakt.


## Prüfung des Kimi-Funds, Messung der Lösertoleranz, Kraft auf mehrere Flächen (12.11.2026)

**Prüfung des Funds** (Beschleunigungsvorschläge von Kimi, gegen Code und diese Datei gelesen, nichts neu gemessen außer unten):
Bestätigt sind: Matrix und Hierarchie werden je Lastfall neu gebaut (`strength/pruefung.py`, `strength/spannungsbild.py`,
`manufacturing/orientation.py`, am Netz `validation/am_netz.py` mit `loese_tetraeder`; Gewinn nur bei zwei oder mehr Lastfällen, Test 1
hat einen); der volle Entwurfsraum wird in der Nachbearbeitung mehrfach gelöst (Nachgiebigkeit „vorher", Spannungsbild Original,
Auslastung „vorher") mit nach dem Code gleicher Matrix; die zweite Netzrechnung für „Spannung Original" (`projekt._schreibe_netzspannung`,
nach eigenem Docstring so teuer wie der Nachweis); der Operator baut über den ganzen Quader (Test 1 bei 2 mm: 14 148 von 46 800
Elementen, 30,2 %, dauerhaft leer); b1n rechnet Dichtefilter und Projektion dreimal; die Brücken-Rückwärtsmessung (2,3 bis 3,3 s von
etwa 27 s je Iteration, nicht bitgleich, Entscheidung des Nutzers offen) ist schon im Spike gemessen. **Nicht übernommen:** der
Konvergenzabbruch (seit 29.10.2026 auf Entscheidung des Nutzers entfernt, `optimize/schleife.py`); float32 liegt mit 2,4 bis 4,4 %
unter Kimis 4 bis 7 % und berührt die Regel float64. Ein Befund nebenbei: `projekt.py` prüft die Festigkeit mit `fertig.schwelle`,
`beurteile()` mit dem Vorgabewert 0,5 (offen, nicht untersucht).

**Konvergenzprotokoll** (`ergebnisse/ansicht_probe/.../lauf_001/verlauf.jsonl`, 1 mm, 150 Iterationen; das 0,8-mm-Protokoll vom 08.11. liegt
nicht im Repository): β und p erreichen ihre Endwerte erst bei Iteration 100. Danach sinkt die Nachgiebigkeit noch von 9,0023 auf
8,9196 (−0,9 %). Ein Abbruch nach „RMS-Änderung unter 0,005 bis 0,01 und Nachgiebigkeit über 10 Iterationen stabil" hätte bei Iteration
121 bis 146 gegriffen: 3 bis 28 Iterationen gespart (2 bis 19 %), Nachgiebigkeit 0,04 bis 0,37 % über dem Endwert. Ein Lauf, ein Bauteil.

**Messung der Lösertoleranz** (`SUCHTOLERANZ`, Test 1, 2 mm, 46 800 Elemente, Produktpfad mit Festigkeit und b1n, 150 Iterationen,
Skript im Scratchpad `bench_tol.py`, Nachgiebigkeit je Variante bei 1e-8 nachgerechnet; Grundvariante dreimal 322,7 / 323,9 / 323,4 s,
Ergebnis bit-gleich):

| Variante | Zeit | Nachgiebigkeit | gewechselte Voxel gegen A |
| --- | --- | --- | --- |
| A 1e-4 (heute) | 323 s | 7,21819 | 0 |
| B 1e-3 immer | 282 s, in der Wiederholung 362 s | 7,21811 | 469 |
| C 1e-2 immer | 245 s | 7,30733 (+1,2 %) | 1449 |
| D 1e-2 bis It. 99, danach 1e-4 | 277 s | 7,30722 (+1,2 %) | 1450 |
| E 1e-3 bis It. 99, danach 1e-4 | 320 s | 7,21846 | 469 |
| F 1e-4 bis It. 99, danach 1e-3 | 315 s | 7,21815 | 1 |
| G 1e-4 bis It. 99, danach 1e-2 | 319 s | 7,21855 | 7 |

**Befund:** Eine gelockerte Toleranz ist kein verlässlicher Zeitgewinn. 1e-2 in der frühen Phase spart 14 bis 24 %, macht aber das
Ergebnis um 1,2 % weicher (der Entwurf liegt dann anders, auch wenn man später auf 1e-4 zurückgeht). Nur spät zu lockern spart 1 bis 3 %
bei praktisch gleichem Entwurf. Bei B weichen zwei Läufe mit bit-gleichem Ergebnis in der Zeit um 80 s voneinander ab (282 und 362 s), die
Grundvariante um 1 s; der Grund ist nicht gefunden. Die mittleren CG-Schritte (A 9,25, B 6,79, C 4,38) folgen der Zeit nicht. **Keine
Änderung am Produkt.** *[A]:* ein Bauteil, 2 mm; die Messung von 2014/2021 (Amir u. a.) und die frühere Messung bei 3 mm mit dem AMG-Löser
sind damit nicht bestätigt, sondern nur nicht widerlegt.

**Kraft auf mehrere Flächen oder Bohrungen** (Nutzer, 12.11.2026; Entscheidung des Nutzers: statisch nach Fläche, die starre Kopplung ist
v2): Konzept, Abschnitt Lastarten, und `docs/v2.md` (Punkt 12) sind ergänzt. Gebaut: `auswahl` einer Kraft darf eine Liste sein
(`KraftAngabe.weitere_auswahlen`, `auswahlen_von`); Voxel gleich je Knoten der Vereinigung, Netz gleichmäßige Flächenlast über die
Vereinigung der Randfacetten, Druck über die Vereinigung der Dreiecke; Erreichbarkeit, Ausnahmezone, Abdeckung, Marker, Liste und Szene
zählen alle Auswahlen; im 3D-Fenster der Knopf „Kraft mehrfach". Tests: `tests/test_kraft_mehrere_flaechen.py` (33) und
`tests/test_ui_kraft_mehrere.py` (10). *[A]:* Auf dem Voxelgitter ist „gleich je Knoten" nur näherungsweise proportional zur Fläche (Rand-
und Eckknoten); der Netzweg ist exakt. Nicht gebaut: starre Kopplung (Verteilung nach Steifigkeit), Pfeil je Stelle im Bild.


## Offene Punkte nach der Prüfung des Kimi-Funds (13.11.2026)

Auftrag des Nutzers: „mache die 4 Punkte wie es am meisten Sinn macht". Die vier Punkte waren der Brücken-Rückwärtsweg (nicht bitgleich),
der Widerspruch bei der Festigkeitsschwelle, der Konvergenzabbruch und die Einträge in `ergebnisse/`.

**1. Brücken-Rückwärtsweg gebündelt, nicht mehr bitgleich.** `Ueberhangfilter._bruecken_rueckwaerts` summiert die Gewichte aller Ankerpaare
je Verschiebung `(sy, sx)` und Ziel vorweg (`_gewicht_dazu`); je Adjungierte bleibt eine Multiplikation und ein Zurückstreuen je
Verschiebung. Die Elementrechnung je Paar (`_normierung`, geteilte Quadratkette) ist unverändert. Das ist die Fassung A des Spikes
`spikes/bruecke_buendeln.py`. **Gemessen** (Test 1, 1 mm, 318.087 Elemente, Produktpfad mit Festigkeit und b1n, 7 Iterationen, je zwei
Läufe im Wechsel, Mittel der Iterationen 2 bis 7): alt 23,81 und 23,89 s, neu 21,59 und 23,06 s je Iteration, also **23,85 → 22,33 s
(−1,5 s, −6,4 %)**; das Ergebnis (Nachgiebigkeit 5,874295) ist in allen vier Läufen gleich. Der Spike hatte 2,3 s geschätzt; die Streuung
der neuen Läufe (1,5 s) ist so groß wie der Unterschied, die Zahl ist also grob. *[A]:* nur die ersten 7 Iterationen gemessen; in der späten
Phase (andere Brückenkandidaten) und bei 0,8 mm nicht. Tests: `tests/test_bruecke_rueckwaerts_buendeln.py` (Zahl der Streuungen je Schicht
durch die Verschiebungen begrenzt, vorher 2952 gegen höchstens 567; Abstand zur eingefrorenen Referenz unter 1e-12 relativ bei fünf Fällen,
anderen Strafexponenten und mehreren Adjungierten). Die Tests der Referenz (`test_bruecke_rueckwaerts_bitgleich.py`) vergleichen den
Rückwärtsweg jetzt mit Toleranz (`_nahe`, 1e-11); der Vorwärtsweg bleibt bitgleich. Der Docstring der Methode sagt das und nennt die Entscheidung.

**2. Festigkeitsschwelle.** `projekt.py` prüfte das gelieferte Bauteil mit `fertig.schwelle`, `beurteile()` dann mit dem Vorgabewert 0,5. Hielt es
bei der Netzschwelle nicht, bei 0,5 aber doch, meldete das Programm „Die Festigkeit hält nicht", und der erste Nachrechnungs-Durchlauf (bewertet
bei 0,5) hielt (`GRUND_ERSTER_HAELT`). Jetzt übernimmt `beurteile(aufgabe, ergebnis, pruefung=festigkeit)` die schon gerechnete Prüfung: der erste
Durchlauf ist das gelieferte Bauteil, und es entfällt eine Lösung je Lastfall und Stufe. Die weiteren Durchläufe der Nachrechnung bewerten weiter
mit 0,5, weil ihre Netzschwelle erst nach der Nachbearbeitung feststünde. Tests: `TestBeurteileMitSchonGerechneterPruefung` in
`tests/test_nachrechnung.py`. *[A]:* Wie oft die beiden Schwellen im Betrieb auseinanderliegen, ist nicht gemessen.

**3. Konvergenzabbruch.** Nicht gebaut: seit 29.10.2026 auf Entscheidung des Nutzers entfernt (fester Iterationsbereich, vorhersagbare Laufzeit).
Das Protokoll des 1-mm-Laufs (siehe oben) hätte 2 bis 19 % der Iterationen gespart; bei Bedarf liegt die Auswertung im Eintrag vom 12.11.2026.

**4. `ergebnisse/`.** Die Liste vom 09.11. (89 Namen) war veraltet: 5 waren über Namen oder Stamm belegt (`amg_150_frisch.npz` und `.stl` nennen
`spikes/archiv/kernauslastung.py` und `spikes/bruecke_buendeln.py`, `ansicht_probe` ist oben zitiert, `tet_mit_festigkeit.stl`,
`amg_lauf_vergleich_150.json`), für 77 weitere nennt ein archivierter Spike oder ein Dokument die Namensfamilie. **Gelöscht wurden 7 Einträge**
(rund 35 MB), die über Namen und Familie nirgends vorkommen und neu erzeugbar sind: `gmsh_ausgang_1mm.stl`, `occ_ausgang_1mm.stl`,
`ftetwild_frisch_boundary.stl`, `netgen_2mm.npz`, `netgen_step_2mm.json`, `netgen_step_2mm.npz`, `kragarm_synthetisch` (der Spike
`kragarm_morphologie.py` erzeugt den Prüfkörper, die Zahlen stehen im Arbeitsstand). `ergebnisse/` hat danach 108 Einträge. `docs/aufraeumliste.md`
und `docs/aufraeumen_ergebnisse_loeschliste.txt` sind angepasst. *[A]:* Die Namenssuche sieht zusammengesetzte Namen nicht; deshalb wurde nur gelöscht,
was auch die Familiensuche nicht fand.


## Gesamtanalyse der Lastarten, Lager und Federn auf mehrere Auswahlen, Lastfälle teilen (13.11.2026)

Auftrag des Nutzers: alle Lastfälle noch einmal durchgehen (Kraft, Kraft an mehreren Punkten, Torsion, Moment), um Fehler zu vermeiden; dazu
Lager, Federlager, Druck und Moment wie die Kraft auf mehrere Flächen oder Bohrungen markierbar zu machen.

**1. Mehrere Auswahlen für Lager, Federlager, Druck und Moment.** Die Konfiguration nimmt bei `auswahl` eine Zuordnung oder eine Liste
(`auswahlen_von`, `auswahlname`: „Name (Auswahl 2)"). Voxel: Vereinigung der Knoten; Netz: Vereinigung der Facetten (Druck: Dreiecke). Torsion und
Bolzenpressung bleiben bei einer einzelnen Bohrung (klare Fehlermeldung „einzelne"). Im 3D-Fenster legt der Knopf „Mehrfach" jede der Arten an.
Tests: `tests/test_lager_feder_mehrere.py` (19), `tests/test_ui_kraft_mehrere.py` (erweitert).

**2. Gesamtanalyse, `tests/test_lastarten_gesamt.py` (52 Tests).** Jede Lastart gegen Gleichgewicht, Einzelauswahl und Netzweg. **Fund:** Der
Netz-Druck auf einer ebenen Auswahl nahm die Randstreifen der Nachbarflächen mit (Facettenfilter ohne Normale). Behoben: `randfacetten_nahe` filtert
nach der Normalen (`NORMALEN_KOSINUS_MIN = 0.9`, mit oder ohne Vorzeichen). *[A]:* Der Filter gilt für ebene Auswahlen; bei stark gekrümmten
Flächen bleibt der Kosinus 0,9 eine Annahme. Hinweis: ein reiner Moment braucht `kraft_N: [0, 0, 0]` ausdrücklich (keine stillen Standardwerte).

**3. Lastfälle teilen sich Matrix und Zerlegung.** Vorher bauten Festigkeitsprüfung (je Stufe), Spannungsbild, Kurzrechnung der Ausrichtung und
Netznachweis die Matrix und die Zerlegung je Lastfall neu; die Optimierung und `nachgiebigkeit_vollstaendig_gefuellt` teilten sie schon.
Neu: `FEOperator.loese_mehrere` und `tetraeder_fe.loese_tetraeder_mehrere` (`loese_tetraeder` ruft sie mit einem Lastfall; SuperLU über `splu` einmal
zerlegt, PARDISO mit einer Zerlegung, iterativ mit einem Mehrgitteraufbau für alle rechten Seiten). Tests: `tests/test_lastfaelle_teilen.py`
(17: Zähler für Zusammenbau und Zerlegung, Gleichheit gegen Einzellösungen, Hüllkurve und Auslastung gegen die einzelnen Lastfälle).
*[A]:* Der Zeitgewinn ist **nicht gemessen**; er wächst mit der Zahl der Lastfälle (bei einem Lastfall null) und ist am Netz mit PARDISO am
größten. Eine Messung steht aus (Regel: ohne Vorher-Nachher-Zahl keine Aussage).

**Testlauf:** `python -m pytest` 3922 bestanden, 1 übersprungen (916 s); `ruff check` und `ruff format --check` sauber. Ein Test (`TestVoxelGegenNetz`,
„kraft auf zwei Flaechen") fiel zunächst durch: Die Voxel verteilen gleich je Knoten, das Netz nach Fläche; bei zwei ungleichen Flächen (1200 und
200 mm²) weicht das Moment um 24,1 von 187 N·mm ab. Das ist die oben genannte Näherung, nicht ein Fehler der Lösung; die Testgrenze ist auf 8 %
der Bezugsgröße gesetzt und der Messwert im Test vermerkt. Eine Gewichtung der Knoten nach ihrer Einflussfläche würde die Abweichung beseitigen (nicht gebaut).


## Beispiel „x achse test": Volumenlasten und die Lasteinleitungszone (13.11.2026)

Bauteil des Nutzers (`examples/x achse test.step`, 200 × 20 × 25 mm; Lager in zwei 5-mm-Bohrungen, fünf 4-mm-Lastbohrungen). Zwei Konfigurationen:
`examples/x_achse_test.yaml` (drei Lastfälle: Kraft auf zwei Bohrungen, Torsion, schräge Kraft auf zwei Bohrungen) und `examples/x_achse_lastarten.yaml`
(Federlager rechts, Druck auf die Stirnseite plus Fliehkraft in Lastfall 1, reines Moment auf zwei Bohrungen in Lastfall 2).

**Fund: Volumenlasten machten das ganze Bauteil zur Lasteinleitungszone.** Zone, Lastschutz vor dem Überhangfilter und die Prüfung der Lastknoten
nahmen alle Knoten mit Kraft ungleich null. Fliehkraft und Schwerkraft treffen jeden Knoten; der Lauf brach mit „kein Element bewertbar" ab. Die
Gesamtanalyse vom selben Tag hatte keinen ganzen Lauf mit Volumenlast gerechnet. Behoben: `Lastfall.einleitung_N` und `angriffsknoten`; der Aufbau
führt die Last an Auswahlen getrennt mit, und Zone, Lastschutz und Knotenprüfung nehmen nur diese. Tests: `tests/test_volumenlast_zone.py` (10).
Weitere Korrekturen: `packe_projekt` schrieb bei einer Liste in `auswahl` (mehrere Auswahlen) einen Fehler (fehlte beim Mehrfach-Umbau); der
Netznachweis meldet die Auslastung je Lastfall statt der laufenden Höchsten.

**Gemessen** (1,33 mm Voxelkante, 150 Iterationen, ohne Nachrechnung):
- `x_achse_test.yaml` bei 50 % Reduktion: 4 lose Teile, 2,58 % zu dünn. Bei 35 %: keine losen Teile, 0,45 % zu dünn (66 Stellen), Festigkeit und
  Netznachweis bestanden (Auslastung am Netz unter 0,03).
- `x_achse_lastarten.yaml` bei 50 %: läuft durch, **beanstandet** (2 lose Teile, 1,57 % zu dünn), der Lauf pendelt noch (Nachgiebigkeit schwankt
  über 20 Iterationen um 6,2 %). Die Nachgiebigkeit des binarisierten Voxelmodells (25.205 N·mm) liegt um den Faktor rund 3300 über der am Netz
  (7,6 N·mm) und rund 140-fach über dem grauen Entwurf (180 N·mm). *[A]:* Ursache vermutlich die losen Teile (Last auf abgetrenntem Material
  ergibt im Voxelmodell eine riesige Verschiebung); **nicht geprüft**, ebenso nicht, ob die Fliehkraft am Netz und im Voxelmodell gleich wirkt.
  Das ist der nächste Schritt, bevor dem Lauf zu trauen ist.

**Nicht geprüft:** dass die „dünnen Stellen" bei 35 % echte dünne Wände sind (der Bericht nennt als dünnstes Merkmal 10 mm; Vermutung: Spitzen an
Stegverbindungen); Zeitgewinn durch das Teilen der Lastfälle (nicht gemessen).

**Nachtrag, Prüfung der Fliehkraft (13.11.2026): die Vermutung „lose Teile" oben war falsch, die Ursache ist die feste Volumenlast.** Am
Ergebnis von `x_achse_lastarten` (binarisiert, Voxel) gerechnet: Lastfall 1 hat 11,1 N Gesamtlast, davon liegen 0,22 N auf Knoten **ohne jedes
Material**. Mit der vollen Last ist die Nachgiebigkeit 2,486e4 N·mm, ohne die Last auf diesen Knoten 9,06 N·mm (Netz: 7,6). Lastfall 2 (ohne
Volumenlast) ist in beiden Fällen gleich (0,779). Ein Knoten ohne Material hat nur die Reststeifigkeit E_min, die kleine Kraft erzeugt dort eine
riesige Verschiebung, und `f·u` wird von ihr beherrscht. Die Auslastung ist davon nicht betroffen (sie rechnet an den tragenden Elementen), deshalb
stimmen Voxel und Netz dort (0,196 gegen 0,198).

Folgen: (1) Die ausgewiesene Nachgiebigkeit des binarisierten Voxelmodells ist bei Fliehkraft und Schwerkraft wertlos. (2) **Schwerwiegender:**
in der Optimierung wirkt dieselbe feste Last auf Knoten, die im Entwurf leer werden. Ihre Energie ist riesig und treibt die Sensitivität, der
Optimierer wird Material dorthin ziehen, wo Last hängt; das passt zu dem pendelnden Lauf (6,2 %) und den losen Teilen. Das ist der Preis der im
Konzept als Näherung beschriebenen „festen Last des vollen Raums" und stärker, als dort beschrieben. **Nicht gemessen:** wie stark die
Optimierung dadurch verzerrt wird (Vergleich mit einem Lauf ohne die Volumenlast steht aus).

**Vorschlag (Konzeptänderung, wartet auf Freigabe):** die Volumenlast dichteabhängig machen, `f(ρ) = Σ_e ρ_e f_e` (Bruyneel/Duysinx,
Design-dependent loading). Die Ableitung bekommt einen Zusatz: `dc/dρ_e = −p ρ_e^(p−1) u_eᵀ K_e u_e + 2 f_eᵀ u_e`. Leere Knoten tragen dann keine
Last, und die Näherungswarnung entfällt. Billigere Zwischenlösung: nur die Auswertung (binarisiertes Modell, Festigkeitsprüfung) auf Knoten mit
Material beschränken; sie behebt (1), nicht (2).

## Dichteabhängige Volumenlasten (13.11.2026)

Auf den Befund oben („feste Volumenlast beherrscht die Nachgiebigkeit") hin umgesetzt, was physikalisch richtig ist: `f(ρ) = f_fest + V ρ`
(`Lastfall.volumenlast`, `einleitung_N`, `kraft_bei`; `fem/lasten.py`: `schwerkraft_elementlasten`, `fliehkraft_elementlasten`,
`volumenlast_matrix`). Ableitungen: Nachgiebigkeit `+2 (Vᵀu)`, Festigkeit `−(Vᵀλ)`. **Gradiententests** gegen Differenzenquotienten (1e-5) für beide
und durch die ganze Kette mit Filter und Projektion (`tests/test_volumenlast_dichte.py`, 15). Festigkeitsprüfung und Spannungsbild rechnen mit der Last
des tragenden Materials. Die Näherungswarnungen im Bericht entfallen; Konzept angepasst. `python -m pytest`: 3947 bestanden, 1 übersprungen.

**Gemessen** am Beispiel `x_achse_lastarten.yaml` (1,33 mm, 150 Iterationen, 50 %), alt gegen neu:
- Nachgiebigkeit binarisiertes Voxelmodell gegen Netz: 25.205 → 7,6 N·mm (Faktor 3300) gegen **2,19 → 2,26 N·mm (+2,8 %)**.
- Masse: Ziel getroffen (+0,04 %). Der Hinweis „Lauf pendelt noch" (6,2 %) steht nicht mehr im Bericht.
- Nachgiebigkeit gegenüber dem vollen Entwurfsraum jetzt 4,81 → 2,24 N·mm: das leichtere Teil trägt weniger Fliehkraft, also ist es steifer relativ zur
  Last; vorher war die Zahl durch die feste Last unbrauchbar. Das ist die erwartete Richtung, nicht gesondert geprüft.
- **Weiter beanstandet:** 3 lose Teile und 3,03 % zu dünne Fläche (277 Stellen). Das hängt nicht an der Volumenlast; bei diesem Bauteil und 50 % wohl
  zu viel Reduktion (bei `x_achse_test.yaml` genügten 35 %). *[A]:* nicht für diese Konfiguration geprüft.

**Berichtigung (13.11.2026):** `x_achse_lastarten.yaml` stand von Anfang an auf **35 %** Reduktion (es entstand aus `x_achse_test.yaml` nach dessen Umstellung auf 35 %);
die Angaben „bei 50 %" in den Einträgen zu diesem Beispiel sind falsch. Ein weiterer Lauf bei 35 % lieferte erwartungsgemäß dieselben Zahlen (Masse 61,722 g,
3 lose Teile, 3,03 % zu dünn). Die losen Teile und die dünnen Stellen bei der Lastarten-Variante haben also **nicht** mit zu hoher Reduktion zu tun; die
Ursache ist offen (Federlager rechts, Druck auf die Stirnseite und die Schutzzonen um sieben Bohrungen sind die Unterschiede zu `x_achse_test.yaml`).
Die Aussage „zu viel Reduktion" oben gilt nicht. Auslastung am Netz 0,039 gegen 0,033 im Voxelmodell (+17 %, Netzvorschrift nicht geeicht).

## Eingrenzung der losen Teile beim Lastarten-Beispiel (14.11.2026)

Je ein Lauf (35 %, 1,33 mm, 150 Iterationen, ohne Netznachweis) mit Teilen der Lasten von `x_achse_lastarten.yaml`:

| Variante | Lastfälle | Lager | lose Teile | zu dünn |
|---|---|---|---|---|
| alle Lasten | 1 (Druck + Fliehkraft), 2 (Moment) | links fest, rechts Feder | **3** | 3,03 % |
| A: ohne Fliehkraft | 1 (Druck), 2 (Moment) | Feder | **2** | 0,98 % |
| B: Feder durch festes Lager ersetzt | 1, 2 | beide fest | 0 | 3,43 % |
| C: nur Moment | 1 | Feder | 0 | 0,21 % |
| D: nur Druck + Fliehkraft | 1 | Feder | 0 | 0,09 % |
| E: nur Moment | 1 | beide fest | 0 | 0,10 % |

Lose Teile treten nur auf, wenn **zwei Lastfälle und das Federlager** zusammenkommen; jede Verkleinerung (ein Lastfall, oder festes Lager) beseitigt sie. Die
Vermutung „Feder + Moment" ist durch C widerlegt. Ein Mechanismus ist nicht belegt; es ist je Variante nur ein Lauf, ein Zufallsbefund ist nicht ausgeschlossen.
Die dünnen Stellen sind bei den Einzellastfällen klein (0,09 bis 0,21 %) und bei zwei Lastfällen groß (1 bis 3,4 %). *[A]:* Die Optimierung hat keine
Zusammenhangsbedingung (nur die Prüfung nachher); lose Teile sind ein bekanntes mögliches Ergebnis (`strength/zusammenhang.py` schließt sie vor dem Lösen aus).
Nicht untersucht: ob eine Zusammenhangsbedingung in der Optimierung oder ein Hinweis in der Oberfläche nötig ist.

## Zeitgewinn durch das Teilen der Lastfälle: gemessen (14.11.2026)

`x_achse_test.yaml`, 1,33 mm, 60.984 Elemente, 3 Lastfälle, direkter Aufruf ohne weitere Last auf dem Rechner, je Verfahren 3 Wiederholungen im
Wechsel. „Alt" bildet das Verhalten vor der Änderung nach: dieselbe Rechnung einzeln je Lastfall (Matrix und Zerlegung je Lastfall); „neu" ist die
geteilte Rechnung.

| Rechnung | alt (je Lastfall) | neu (geteilt) | Änderung |
|---|---|---|---|
| `pruefe_festigkeit` (3 Stufen × 3 Lastfälle) | 34,5 s (35,1 / 34,3 / 34,1) | 17,1 s (17,4 / 17,0 / 16,9) | **−50 %** |
| `bewerte_festigkeit` (Kurzrechnung einer Lage) | 11,3 s | 5,6 s | **−51 %** |

Die Streuung liegt unter 3 %. Nicht gemessen: Spannungsbild und Netznachweis (dort spart es eine Steifigkeitszusammensetzung und eine Zerlegung je weiterem
Lastfall; die Größe hängt von Netz und Löser ab). Bei einem Lastfall ändert sich nichts. *[A]:* Die Nachbildung von „alt" durch drei Einzelaufgaben
enthält je Aufruf auch die Zusatzarbeit der Prüfung (Zusammenhang, Glättung), die im neuen Weg ebenfalls je Lastfall anfällt; der Unterschied kommt
aus Zusammenbau und Zerlegung.

## Hohlräume statt „loser Teile"; dünne Stellen und Voxelkante (14.11.2026)

**Die „losen Teile" waren geschlossene Hohlräume.** Die STL der beanstandeten Läufe zerfiel in einen Hauptkörper und Schalen mit **negativem** Volumen
(wasserdicht): beim Lastarten-Lauf zwei Luftblasen (0,07 und 0,42 mm³, je 16 Dreiecke), bei Variante A ein Hohlraum von 710 mm³ (23 × 10 × 5 mm). Die
Netzprüfung zählte jede Schale als Körper und schrieb „lose Teile … abgesprengte Bruchstücke"; das war falsch benannt. Die früheren Eintragungen zu „losen
Teilen" (auch die Tabelle der Varianten A bis E und die Vermutung zu Federlager und Mehrlastfall) beschreiben also Hohlräume; dass sie nur bei zwei
Lastfällen mit Federlager auftraten, ist je Variante ein Lauf und bleibt ungeklärt.
Umgesetzt: `postprocess/netz.fuelle_geschlossene_hohlraeume` füllt Hohlräume (Flächennachbarn, ohne Verbindung zum Gitterrand, ohne Element der leeren Zone) mit
Dichte eins; `fertiges_netz` wechselt dazu mit der Schwellensuche ab (höchstens `HOHLRAUM_DURCHGAENGE` = 3 Runden), damit das Zielvolumen stimmt; Warnung mit der
Zahl der Elemente. `pruefe_netz` unterscheidet lose Teile (positives Volumen) und geschlossene Hohlräume. Gemessen an den vorhandenen Dichtefeldern (ohne
CAD-Schritt): Variante A 325 Elemente gefüllt, 1 Körper ohne Mangel; Lastarten-Lauf 4 Elemente, 1 Körper. Tests: `tests/test_hohlraeume.py` (12);
`python -m pytest` 3960 bestanden, 1 übersprungen. *[A]:* Ein Hohlraum in der Optimierung ist damit nicht verhindert, nur nachträglich gefüllt (Masse +1 bis 2 % in
Variante A, danach durch die Schwellensuche auf das Ziel korrigiert).

**Dünne Stellen.** Die Stellen sind große zusammenhängende Gebiete (75 bis 110 mm² je Schicht über viele Schichten), also zu schmale Streben. Nachgemessen an den
STL (ohne Ausnahme der geschützten Zonen, 0,4 mm Schichten): bei Forderung 4 mm bleiben 4 bis 8 % der Fläche zu dünn, bei 3,0 mm 0 bis 0,6 % – die Streben sind
etwa 3,0 bis 3,5 mm breit. **Voxelkante als Ursache gemessen:** `x_achse_test.yaml` (35 %, 3 Lastfälle), Forderung 4 mm:

| Voxelkante | Voxel je 4 mm | zu dünne Fläche (Bericht) |
|---|---|---|
| 2,0 mm (Gitter löst 6 mm) | 2 | 0,07 % |
| 1,33 mm | 3 | 0,45 % (66 Stellen) |
| 1,0 mm | 4 | **0,01 % (3 Stellen)** |

Die Warnung des Programms („mit Voxelkante 1,33 mm gälte 4 mm") führt also genau an die Grenze, bei der Streben unter das Soll schrumpfen. *[A]:* Je ein Lauf je
Kante; die Faustregel „3 Voxel je Mindestdurchmesser" ist im Konzept eine Annahme. **Vorschlag (Konzeptänderung, wartet auf Freigabe):** die Voxelkante für den
Mindestdurchmesser auf 4 Voxel ansetzen oder die Warnung entsprechend ändern. Auch 3 Stellen (0,01 %) führen zum Urteil „beanstandet"; ob die Meldeschranke dafür
zu streng ist, ist nicht untersucht.

### Entscheidung zur Voxelkante: nur ein Hinweis (14.11.2026)

Der Nutzer stellt den Mindestdurchmesser selbst ein; das Programm rechnet weiter mit dem größeren von seinem Wert und 3 × Voxelkante
(`wirksamer_mindestdurchmesser`, unverändert). Die Untergrenze von 3 Voxeln bleibt, der Wert des Nutzers wird nicht angehoben. **Neu:**
`knappheitshinweis` (`core/problem.py`) meldet, wenn die Druckbarkeit bindet und der Mindestdurchmesser unter 4 Voxeln liegt
(`EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER = 4`), mit der empfohlenen Voxelkante. Er steht in `vorgabenwarnungen` (Oberfläche, Konfiguration) und in
den Warnungen der Aufgabe (Bericht), jeweils ohne Doppelung. Die Meldeschranke („beanstandet" ab 3 Stellen) bleibt unverändert.
*[A]:* Die 4 Voxel stützen sich auf je einen Lauf je Voxelkante (0,45 % gegen 0,01 %). Tests: `tests/test_knappheitshinweis.py` (8); drei bestehende
Tests, die auf genau 3 Voxeln saßen, prüfen nun „nur dieser Hinweis" bzw. nutzen 4 Voxel. Volle Reihe vor der Testanpassung: 3965 bestanden, 3 davon
durch den neuen Hinweis erwartbar gescheitert (jetzt angepasst und grün); ruff sauber.

### Nachtrag: Durchsicht des Knappheitshinweises (14.11.2026)

Opus-Durchsicht von dc8ec94 (nur gelesen). **Logik an den Grenzen richtig** (4 Voxel, 3,99, Gleichstand mit der Rechenuntergrenze: stets genau ein Hinweis).
Behoben: Anzeige 3,995 bis unter 4 Voxel hieß "4" (jetzt abgerundet auf Hundertstel), Docstring der Konstante mit "je ein Lauf, [A]", Tests für 3,99, 3,997,
Gleichstand mit Toleranz, Entdoppelung in `Aufgabe.warnungen` (genau einmal); drei Tests prüfen nun "genau ein Hinweis" statt "nur dieser Hinweis nicht ausgeschlossen".
**Damals offen, seither erledigt (am 22.11.2026 im Code und im Konzept geprüft: `EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER = 4`, `konzept.md` Zeilen 121 und 184, Eintrag unten):** Die Oberfläche empfahl damals weiter d/3 (Schiebertext `fenster.py:2357`, Prüfansicht `pruefansicht.py:416`, Startwert neuer Entwürfe
`entwurf.py:152/193`, alter Hinweis `rechenhinweis`), sodass jedes neue Projekt den Knappheitshinweis schon beim Öffnen zeigt. Dazu steht die zweite Grenze (4 Voxel) nicht im
Konzept (121, 184, 659, 802): Abweichung ohne Freigabe, Ergänzung nur als Vorschlag. Feste "3" statt `VOXELTEILER` in `pruefansicht.py:393/418` (älter als dieser Commit).
Flackern (Python-Fenster): Ein ganzer Lauf (266 s) startet keinen Unterprozess (gemessen, 10-ms-Beobachtung); der Oberflächenlauf ist nicht gemessen; der Nutzer meldet sich, wenn es wiederkommt.

### Haken Mindestdicke (14.11.2026)

Anlass (Nutzer): Wie bei Brücke und Support soll die Mindestdicke abschaltbar sein; was dazu gehört, wird dann nicht mehr gerechnet. **Gebaut:** Haken `mindestdicke_aktiv`
(`core/problem.py`, `config/*`, `projekt.py`, Fenster, Prüfansicht). Aus = keine Forderung (Feld darf fehlen oder 0 sein), keine Messung "zu dünn" am Netz, keine Hinweise
(`rechenhinweis`, `knappheitshinweis`), Schritt "mindestdicke" im Urteil "nicht angefordert". Die eine Regel "aus gilt d_rechnen" steht in `wirksamer_mindestdurchmesser`
(Kennung `bindet == "aus"`). Fehlt der Haken in einer älteren Datei, gilt er als an, mit Hinweis (ein Satz für alle fehlenden Haken, `_fehlende_haken_hinweis`).
**Gemessen (Zeit je Iteration, Gitter 202 x 27 x 22, Zufallsdaten, nicht der echte Lauf):** Dichtefilter vorwärts plus rückwärts 35 bis 65 ms (3 bis 4 mm Mindestdurchmesser)
bei rund 4.400 ms je Iteration (Winkel-Lauf, 1 mm), also etwa 1 %; Brückenfilter rückwärts 2.540 ms bei 10 mm Brückenlänge gegen 25 ms bei 0. Darum bleibt der Dichtefilter bei "aus"
(kleinster Radius, 3 Voxel), er wird nicht entfernt: ohne Filter drohen Schachbrettmuster und Voxelabhängigkeit (Eigenschaft des Verfahrens, hier nicht gemessen [A]).
Flackern (Python-Fenster): ein ganzer Lauf (266 s) startete keinen Unterprozess (10-ms-Beobachtung); Oberflächenlauf nicht gemessen; Nutzer meldet sich bei Wiederkehr.
**Damals offen, seither erledigt (22.11.2026 geprüft, siehe Eintrag unten):** d/4 als Empfehlung (Schiebertext, Prüfansicht "größte sinnvolle Voxelgröße", Startwert `entwurf.py`, alter Hinweis `rechenhinweis`) wartet auf die Entscheidung des Nutzers;
`vergleiche_maschine` meldet bei "aus" 0 gegen 3 weiterhin als Abweichung beim Mindestdurchmesser (gewollt, der Wert ist verschieden); `printers/fdm_0p4_duese.yaml` und die
x-Achse-Beispiele haben keine Haken (lesbar, Sammelhinweis). Bericht: Abschnitt Fertigung zeigt bei "aus" keine eigene Zeile "gefordert: aus", nur die Eingabezeile "Mindestdicke".

### Flackern des "Python"-Fensters: Ursache gefunden und behoben (14.11.2026)

**Ursache (gemessen):** Die Oberflächentests (`tests/test_ui_*.py`) erzeugten echte, sichtbare Qt-Fenster ohne Titel; Qt nennt sie dann wie das Programm, also "python"
(Klasse `Qt683QWindowIcon`, 656 x 519). Fensterbeobachtung (`EnumWindows` alle 5 ms) bei einer einzigen UI-Testdatei: 5 sichtbare Fenster in 10 s. **Nicht die Ursache:** ein Lauf
(266 s, 10-ms-Prozessbeobachtung: kein Unterprozess), das Programm selbst (kein `subprocess` außer CalculiX) und meine Werkzeuge (kein Konsolenfenster). Das Flackern trat auf, wenn
ich oder ein Subagent die Testreihe lief. **Behebung:** `tests/conftest.py` setzt `QT_QPA_PLATFORM=offscreen` (mit `setdefault`, zum Ansehen überschreibbar). **Nachher:** 0 sichtbare Fenster bei drei
UI-Testdateien (darunter `test_ui_projekt.py` mit `show()`); 166 UI-Tests grün. Neuer Test `tests/test_qt_unsichtbar.py`. *[A]:* Der Oberflächenlauf des Programms selbst (nicht der Tests) wurde nicht beobachtet;
dort sind die Fenster gewollt sichtbar.

### Empfehlung d/4 und Filter der Kurzrechnung (14.11.2026)

**d/4 umgesetzt (Nutzer: "wenn das am besten ist").** `groesste_voxelgroesse_mm(d)` liefert d / `EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER` (4); daran hängen der Text unter dem Schieber,
die Prüfansicht ("d_min / 4 (empfohlen)"), der Startwert neuer Entwürfe (`voxelgroesse_fuer`) und `rechenhinweis` ("Mit Voxelkante d/4 gälte d"). **Unverändert:** die Rechenuntergrenze
`VOXELTEILER = 3` und der Wert des Nutzers. Startwert bei d = 1,8 mm: 0,45 statt 0,6 mm, rechnerisch rund 2,4-mal so viele Elemente ((0,6/0,45)^3), also mindestens so viel mehr Zeit und Speicher
(Elementzahl am x-Achse-Beispiel gemessen: 60.984 bei 1,33 mm, 119.988 bei 1,0 mm, Faktor 1,97). Konzept an vier Stellen ergänzt (121, 184, 661, 804). 501 gezielte Tests grün.
**Fund bei der Durchsicht (Opus):** `ERWARTETE_WARNUNG` in `manufacturing/orientation.py` suchte den Satz "ist größer als ein Drittel ...", den es seit der Mindestdurchmesser-Regel nicht mehr gibt; der Filter
filterte nichts, und der zugehörige Test prüfte nichts. Die Kurzrechnung (grobe Voxelkante) reichte "löst erst ..." und "umfasst nur ..." an den Nutzer durch (im Test bestätigt, vor der Korrektur rot).
Behoben: `erwartete_warnungen(d, h)` bildet die Texte aus `rechenhinweis`/`knappheitshinweis` selbst (zur groben **und** zur eingestellten Voxelkante); 70 Tests der Ausrichtung grün.
**Offen:** (1) Großes Bauteil: Der Startwert 0,45 mm hat keine Speicherschranke; "Test 1" brauchte schon bei 0,6 mm 23 GB. Nicht gemessen, es greift der RAM-Limiter (63ad8f4) und die Schätzung
unter dem Schieber [A]. (2) Die Kurzrechnung reicht weiterhin die Brückenwarnung "kleiner als zwei Voxelkanten" zur groben Voxelkante durch; ob sie dort erwartet ist, ist nicht entschieden.
(3) `test_core_problem.py::test_gitter_nummerierung_stimmt_mit_pymoto` scheitert, wenn vorher in derselben Sitzung eine Qt-Anwendung lief (pymoto lädt das TkAgg-Backend nicht mehr); in der
vollen Reihe in der Reihenfolge ohne Befund, einzeln grün. Ursache nicht untersucht.

### Startwert der Voxelkante und Speicher (14.11.2026)

**Befund (aus der Speicherschätzung berechnet, [A]):** Mit d/4 startet ein neues Projekt (d = 1,8 mm) bei 0,45 mm. Am x-Achse-Bauteil (202 x 27 x 22 mm) sind das 1,3 Mio. Elemente,
nach `speichergrenze.py` 21 GB für die Optimierung, also **Abbruch vor dem Lauf** (alter Startwert 0,6 mm: 8,9 GB, nur Warnung zum Nachweis). **Behoben:** `groesste_elementzahl(frei_gb)`
(`optimize/speichergrenze.py`, gleiche Schätzfunktionen und Sicherheit wie `pruefe_speicher`) und `voxelgroesse_fuer(..., verfuegbar_gb)`: die Kante startet so fein, wie es der Speicher zulässt,
nie feiner als die Empfehlung d/4 und **nie gröber als die Rechenuntergrenze d/3** (sonst höbe sie den Mindestdurchmesser des Nutzers an; erster Entwurf bei 12,4 GB frei ergab 1,4 mm, daher der
Deckel). Das Fenster liest den freien Speicher (`_neu_aus_modell`) und zeigt bei gröberem Start einen Hinweis (Warnfeld). Beispiel x-Achse: frei 24 GB -> 0,51 mm (925.890 Elemente, Spitze 20,9 GB);
frei 12,4 GB -> 0,6 mm (Deckel); frei 40 GB -> 0,45 mm. **Annahmen:** die Koeffizienten der Speicherschätzung (ein Bauteil, zwei Voxelkanten); die Quaderzahl der Ausdehnung überschätzt die
Elementzahl nicht-quaderförmiger Teile (sicher, aber evtl. zu grob). Der freie Speicher wird beim Anlegen gelesen; er schwankt (hier 12,4 GB mit laufendem Browser).

### STEP-Export am x-Achse-Bauteil: Volumenprüfung lehnte einen gültigen Körper ab (14.11.2026)

**Anlass:** Ende-zu-Ende-Prüfung des STEP-Exports nach den Änderungen des Tages (Roadmap 1.1 bis 1.4 galten als erledigt). `export-step` am Lauf `x_achse_test_ergebnisse/lauf_001` (35 %, 1,33 mm,
3 Lastfälle, Hohlzylinder-Zonen) scheiterte nach drei Versuchen: "kein gültiger STEP-Körper". Der Winkel-Lauf desselben Tages exportierte ohne Fehler (16 s, 2.126 Flächen, 5,8 MB, 19.346 mm³).
**Gemessen:** (1) *Hohlräume widerlegt:* Das Netz des Laufs hatte vier Schalen (Körper plus drei Hohlräume von zusammen 24 Dreiecken, Lauf vor der Hohlraumfüllung). Ohne sie scheiterte der Export genauso;
mit ihnen gelingt er nach der Korrektur. (2) *Ursache:* `exportiere_step` lehnte den Kandidaten wegen des Volumens ab (46.066 mm³ gegen 95 % der erwarteten 48.895 mm³), nicht wegen Ungültigkeit. Die Erwartung
nahm das ganze Netz an ("der Schnitt mit dem CAD nimmt höchstens Ausbuchtungen der Glättung weg"); bei diesem dünnen Teil ragt die Voxelfläche außen über das CAD und der Schnitt entfernt 5,8 % des Volumens.
Der Kandidat stimmte mit dem unabhängig erzeugten `ergebnis.stl` (46.038 mm³) auf 0,06 % überein. **Behoben:** `_erwartetes_volumen` rechnet (Netz ohne Zonen geschnitten mit dem facettierten CAD) plus Zonen
(Netz-Boolean, unter 0,1 s); am Lauf 46.287 erwartet gegen 46.066 tatsächlich (-0,48 %). Neu: `grund_gegen_kandidat` nennt den Ablehnungsgrund mit Zahlen im Protokoll und in der Fehlermeldung (vorher "ungültig
oder im Volumen abweichend"). Tests: `TestGrundGegenKandidat` (5), `test_ein_netz_das_ueber_das_cad_hinausragt_wird_nicht_abgelehnt` (dünne Platte; vor der Korrektur rot mit 6.400 gegen 95 % von 8.467 mm³).
**Ergebnis am unveränderten Lauf:** `export-step` 74 s, 1 Körper (4 Schalen: Außenhaut und drei Hohlräume), im CAD-Kern gültig, 12.363 Flächen, 38,1 MB, Volumen 46.066 mm³ (STL 46.038, +0,06 %).
*[A]:* Die Erwartung ist an zwei Bauteilen geprüft (Winkel, x-Achse). Die Schranken 0,95 und 1,01 bleiben unverändert. Im CAD des Nutzers wurde die Datei nicht angesehen (Roadmap 1.5).
Der Fund zeigt: **Die vorhandenen Tests (Quader mit Loch) bildeten ein dünnes Teil, dessen Netz über das CAD hinausragt, nicht ab.** Seit wann der Export an solchen Teilen scheiterte, ist nicht untersucht. Nächster Schritt laut Auftrag: Brückenfilter ansehen und messen (Gedächtnis `todo-brueckenfilter-nach-step-export`).

### Brücke rückwärts: schneller durch Puffer, Rahmen und Stapel (14.11.2026)

**Auftrag (Nutzer):** Den Brückenfilter nach dem STEP-Export ansehen und messen, ob er schneller wird. **Gemessen, vorher** (Entwurfskette, vorwärts und rückwärts mit 3 Adjungierten, Median, `messe_bruecke.py`, Zufallsentwurf):
Winkel 57.288 Elemente 1,566 s (Brücke aus 0,049 s), x-Achse 1,33 mm (60.984) 0,491 s, x-Achse 1,0 mm (119.988) 2,076 s; vorwärts 0,01 bis 0,03 s. Im echten Winkel-Lauf (12 Iterationen, cProfile): 1,8 s von 4,42 s je Iteration
im Brückenrückwärtsweg, davon `_normierung` rund 44 %, `_brueckenkandidat` rund 28 %, `_brueckenvorrat` rund 15 %; etwa 130 Paare je Schicht, rund 0,3 ms je Paar und Schicht. **Hypothese teilweise bestätigt (Opus):** bei kleinen Schichten dominiert
der Python-Aufwand je NumPy-Aufruf (rund 60 je Paar), bei großen die Rechnung (drei `pow` mit nicht ganzem Exponenten, rund 16 ns je Zelle). **Geändert** (`manufacturing/ueberhang.py`, Opus, 4 bitgleiche und 1 nicht bitgleiche Änderung):
wiederverwendbare Puffer mit `out=` in `_hoch_mehrere` und `_normierung`; Rechnen nur im Rechteck um die Zellen mit `gemeinsam_k != 0` (`_rahmen_von`, am Winkel im Mittel 41 % der Schicht); Gewichte je Richtung als Stapel über den
Versatz (`_gewicht_dazu` entfallen); gestapelter Vorrat (`Brueckenvorrat.rho_stapel`). **Nicht bitgleich:** der Vorfaktor der Normierung kommt aus der Wurzel des Kandidaten (`Kandidat.wurzel`) statt aus zwei `pow`
(`M^(P/q-1) S^(1/q-1) = wurzel/(M S)`), nur bei geradem ganzem P, q > 0 und `M^P >= 1e-290` in jeder Zelle mit M > 0, sonst wie bisher. Abweichung zur Basis höchstens 4,0e-16 im Maß des Tests (Grenze 1e-12), je Element
mit |g| > 1e-8 max bis 3,3e-12; vorwärts weiter bitgleich; 300 Vergleiche der bitgleichen Teile alle gleich. **Verworfen, mit Zahlen:** Kandidat nur im Rahmen von `summe < 1` rechnen (kein Gewinn, bei P = 2,5 falsch);
`_hoch` statt `pow` im Rückwärtsvorrat (5 bis 10 % schneller, aber Gradient bis 1,6e-11, über der Testgrenze).
**Gemessen, nachher** (Opus, abwechselnd, Rückwärtsweg mit 3 Adjungierten): Winkel 1,505 -> 1,216 s (-19,2 %), x-Achse 1,33 mm 0,476 -> 0,381 s (-20,0 %), x-Achse 1,0 mm 1,995 -> 1,460 s (-26,8 %); x-Achse 0,72 mm (310.800 Elemente,
ein Durchgang, 3 Wiederholungen) 13,75 -> 6,72 s (-51 %). **Unabhängig nachgemessen (Sonnet, nacheinander, gegen die eigene Basis):** -18,3 %, -16,9 %, -26,4 %. Speicherspitze (tracemalloc): 6,1 -> 6,5 MB, 19,1 -> 20,8 MB, 46,9 -> 51,0 MB.
Tests: `tests/test_bruecke_rueckwaerts_schneller.py` (9: kurzer gegen langen Weg, Rückfall bei kleinem M, Zellen ohne Terme, nur gerades P, `_hoch_mehrere` mit Puffern, `_rahmen_von`); die Bitgleich- und Bündeltests bleiben grün.
**Volle Reihe: 4074 bestanden, 1 übersprungen.**
*[A], nicht gemessen:* Test 1 bei 318.000 Elementen; die späte Phase eines Laufs (scharfe Entwürfe, dort greift öfter der lange Weg); andere Brückenlängen und Winkel; ganze Optimierungsläufe (hier nur die Filterkette, mit Zufallsentwurf);
die Ursache der -51 % bei großen Schichten (vermutlich das Anlegen großer Felder, nicht getrennt gemessen). Der Test zur Änderung entstand **nach** der Änderung (gezeigt, dass er Fehler findet: ohne die Schutzbedingung 3 rote Tests).
Frühere Einträge zur Brücke (03.11. Fassung D, 13.11. Bündelung) gelten für den Rückwärtsweg nur noch als Vorgeschichte. Die Messskripte liegen im Sitzungsordner (`scratchpad\brueckenprofil`), nicht im Projekt.

### Doppelklick auf eine `.sopt`: Dateizuordnung und Korrektur des Öffnens (14.11.2026)

**Auftrag (Nutzer):** "es soll funktionieren wie eine 3MF-Datei beim Drucker": Datei anklicken, das Programm öffnet sich mit allen Werten, dem Bauteil und dem Stand, mit allen Läufen. Zwei Teile; dies ist Teil 1.
**Gefunden (Test rot gesehen):** `cli.haupt` rief `_projekt_oeffnen` für jeden Befehl mit einer `.sopt` auf, auch für `oberflaeche`. Die Oberfläche bekam dann `...\arbeit\<hash>\projekt.yaml` statt der Projektdatei (keine Läufeliste, "Speichern" nicht in
die `.sopt`). Behoben: `_projekt_oeffnen` kehrt für `oberflaeche` zurück; `Hauptfenster.oeffne` öffnet die Datei selbst.
**Gebaut:** `dateizuordnung.py` (Registry, Benutzerzweig `HKCU\Software\Classes`, kein Administrator; `.sopt` -> `Strukturoptimierer.Projekt`, Öffnen-Befehl `"<pythonw.exe>" -m strukturoptimierer oberflaeche "%1"`;
`trage_ein`, `entferne`, `pruefe`; fremde Zuordnung wird nicht überschrieben, bei `entferne` in Ruhe gelassen; Explorer wird benachrichtigt). Kommando `strukturoptimierer dateizuordnung [--pruefen | --entfernen]`.
`fehlerprotokoll.py` und ein Fehlerhaken in `starte()`: Ohne Konsole (`pythonw`) gibt es keinen `stderr`; unerwartete Fehler stehen in `%LOCALAPPDATA%\strukturoptimierer\fehler\fehler_<Zeit>.log` und in einem Fenster.
Tests: `tests/test_sopt_doppelklick.py` (22; die Registry-Tests laufen in einem eigenen Testzweig unter `HKCU\Software\StrukturoptimiererTest\<uuid>`, nie in der echten Zuordnung). Volle Reihe: 4096 bestanden, 1 übersprungen.
**Gemessen:** der Aufruf, den Windows beim Doppelklick ausführen würde (`pythonw -m strukturoptimierer oberflaeche "x_achse_test.sopt"`, Qt `offscreen`): läuft 20 s ohne Fehler, kein Unterprozess, 466 MB, kein Fehlerprotokoll.
*[A], nicht geprüft:* die tatsächliche Eintragung in die Registry des Nutzers und ein echter Doppelklick im Explorer (wartet auf das Ja des Nutzers, ändert eine Einstellung seines Kontos); Verhalten bei einem zweiten Doppelklick, während das Programm schon läuft (es öffnet ein zweites Fenster, nicht
geklärt, ob das gewünscht ist); kein eigenes Dateisymbol (der Explorer zeigt das allgemeine Symbol).
**Teil 2 offen:** Läufe in die Datei (Gedächtnis `sopt-wie-3mf-doppelklick`): Arbeitsordner als Cache, die `.sopt` ist die Wahrheit, Läufe ohne Checkpoint und ohne STEP-Exporte, Übernahme alter `_ergebnisse`-Ordner.

### Läufe in der Projektdatei: wie eine 3MF, alles in einer Datei (14.11.2026)

**Auftrag (Nutzer):** "ich will einfach nur, dass es funktioniert wie eine 3MF-Datei beim Drucker": eine Datei, alles drin, auch alle Läufe. Teil 2 von zwei Teilen (Teil 1: Dateizuordnung, siehe oben).
**Vorher:** Die Läufe lagen in `<Name>_ergebnisse/lauf_NNN` NEBEN der `.sopt`; wer nur die Datei kopierte, verlor sie.
**Entwurf (Konzeptänderung am Projekt-Vorschlag `docs/archiv/vorschlag_projekt.md`, dort vermerkt):** Die Datei ist die Wahrheit, die Läufe stehen unter `ergebnisse/lauf_NNN/...`. Gerechnet wird in einem **Arbeitsordner** (`ergebnisordner`,
jetzt `<Arbeitsordner des Programms>/<Kennung>_ergebnisse`, nicht mehr neben der Datei), sodass der vorhandene Code für Läufe, Läufeliste und Ergebnis-Öffnen unverändert Ordner liest. `bereite_laeufe_vor` holt beim Öffnen die Läufe aus der Datei
(die Datei gewinnt bei gleichem Namen), trägt Läufe nach, die nur im Arbeitsordner stehen (Programm vor dem Übernehmen beendet), und übernimmt einen alten Ordner `<Name>_ergebnisse` neben der Datei einmalig. `uebernimm_laeufe` schreibt
die Läufe nach jedem Lauf (Fenster und Kommandozeile) und beim Speichern atomar in die Datei; es geht nie ein Lauf verloren, Läufe werden nur ergänzt oder ersetzt. `kopiere_laeufe` nimmt sie bei "Speichern unter" mit,
`packe_projekt` behält vorhandene Läufe beim Neupacken (Strg+S). **Nicht in die Datei:** `checkpoint.npz` (rund 10 MB, nur zum Fortsetzen) und STEP-Exporte (38 bis 290 MB, jederzeit neu erzeugbar). Die Dateizeit der Läufe bleibt die des Rechnens
(Fehler beim Entpacken gefunden und behoben: die Läufeliste zeigte die Entpackzeit). `packe_archiv`: die Projektdatei im Archiv trägt die Läufe nicht noch einmal, sie kommen als Ordner `<Name>_ergebnisse`.
**Gefunden beim Bau (Test rot gesehen):** ein Lauf, der nie in die Datei kam (Programm vorher beendet), wurde erst beim nächsten Lauf nachgetragen; jetzt prüft `bereite_laeufe_vor` billig die Namen und trägt ihn beim Öffnen nach.
**Tests:** `tests/test_laeufe_in_datei.py` (22), drei Tests im Fenster (`test_ui_laeufe.py`: fertiger Lauf steckt in der Datei, Speichern unter nimmt Läufe mit, Strg+S verliert keinen); vier alte Tests, die den Ort "daneben" festhielten
(`test_cli_projekt` 2, `test_ui_projekt` 1, `test_projektdatei` 1), auf den Arbeitsordner und den Inhalt der Datei umgestellt (Aussage unverändert). **Volle Reihe: 4121 bestanden, 1 übersprungen.**
**Gemessen (Ende zu Ende an einer Kopie von `x_achse_test.sopt`):** alt 8 KB Datei plus 16,9 MB Ergebnisordner daneben; nach dem ersten Öffnen 4,1 MB mit `lauf_001` darin (6,1 MB entpackt, Checkpoint draußen); NUR die umbenannte `.sopt` in einem anderen Ordner
mit leerem Arbeitsordner listet `lauf_001` ("beanstandet", Zeit 13.11. 13:06) ohne Ergebnisordner daneben; das Fenster (offscreen) öffnet sie in 3,2 s, zeigt das Ergebnis des Laufs, Titel "Strukturoptimierer - Mein Bauteil".
**Zeit und Größe (gemessen, Läufe = Kopien von lauf_001):** je Lauf rund 4,1 MB in der Datei (20 Läufe = 83 MB). Schreiben der Datei 0,26 s bei 1 Lauf, 0,95 s bei 5, 1,84 s bei 10, **3,6 s bei 20 Läufen** (linear, die Datei wird je Übernahme atomar neu geschrieben,
vorhandene Einträge werden dabei neu komprimiert); Prüfen ohne Änderung 0,23 s bei 20 Läufen; Öffnen mit 20 Läufen auf einem frischen Rechner 2,1 s, bei schon entpackten Läufen 0,07 s.
*[A], nicht gemessen / nicht entschieden:* mehr als 20 Läufe oder größere Läufe (bei 0,8 mm ist der Lauf größer); die Rewrite-Zeit könnte durch rohes Kopieren der unveränderten Einträge ohne Neukomprimieren sinken (nicht versucht);
Läufe lassen sich nicht aus der Datei löschen (es gibt keine Funktion dafür, der Arbeitsordner und die Datei werden nur ergänzt); Konflikt bei gleichem Laufnamen aus zwei Rechnern: die Datei gewinnt, ein lokaler, nie übernommener Lauf gleichen Namens geht dabei verloren
(durch das Übernehmen nach jedem Lauf selten); die echte Windows-Zuordnung und ein Doppelklick im Explorer sind nicht ausprobiert (warten auf das Ja des Nutzers).

### Name Voxwerk, Logo und echte Dateizuordnung (14.11.2026)

**Nutzer:** "ja mach das" (Zuordnung eintragen) und: Name **Voxwerk**, Logo in `logo/`. Später: "ja doppelklick funktioniert" (vom Nutzer selbst bestätigt).
**Name und Logo.** `ressourcen/__init__.py` (`NAME`, `logo_png()`, `logo_ico()`); `scripts/logo_erzeugen.py` erzeugt aus `logo/voxwerk_logo_programm_1024.png` das Logo (1024, RGBA) und `voxwerk.ico` (10 Größen von 16 bis 256, PNG im ICO-Container;
mit Qt, ohne neue Abhängigkeit); beides steht in `src/strukturoptimierer/ressourcen/` und in `package-data`. Sichtbar: Fenstertitel "Voxwerk - <Projekt>", Fenstersymbol, Anwendungsname (Fenster ohne Titel hießen "python"), Taskleisten-Kennung
(`setze_programmkennung`, damit die Taskleiste das Logo statt `pythonw` zeigt), Dateityp `Voxwerk.Projekt` / "Voxwerk-Projekt" mit Logo als Dateisymbol (`DefaultIcon`) und "Mit Voxwerk öffnen", Berichtstitel "Voxwerk -- Bericht" (Übersetzung angepasst),
Titel der CalculiX-Gegenprobe, Fehlerprotokoll. **Bewusst nicht umbenannt:** Paket und Befehl `strukturoptimierer`; der `QSettings`-Schlüssel (sonst gehen "zuletzt geöffnet" und Fenstergröße verloren); `docs/` und `CLAUDE.md`.
**Eingetragen (auf Ja des Nutzers):** `strukturoptimierer dateizuordnung` schrieb in `HKCU\Software\Classes`: `.sopt` -> `Voxwerk.Projekt`, Dateisymbol, Öffnen-Befehl `"...\pythonw.exe" -m strukturoptimierer oberflaeche "%1"`. **Gemessen (echter Doppelklick, `os.startfile`, an einer Kopie):**
pythonw 0,4 s nach dem Auslösen, Fenster nach 6,1 s, Titel "Voxwerk - Mein Bauteil", großes und kleines Symbol gesetzt, keine Unterprozesse (keine Konsole), 661 MB, schließt sich nach WM_CLOSE sauber, kein Fehlerprotokoll.
Tests: `tests/test_voxwerk.py` (14: Ressourcen, ICO-Aufbau, Titel, Symbol, Berichtstitel, Dateityp, Taskleisten-Kennung). **Volle Reihe: 4135 bestanden, 1 übersprungen.**
*[A], nicht geprüft:* Das Symbol der `.sopt` im Explorer (er aktualisiert seinen Symbol-Cache nicht immer sofort); `DefaultIcon` zeigt auf die Datei im Quellordner (`E:\Projekte\strukturoptimierer\src\...`); wird das Paket verschoben, `strukturoptimierer dateizuordnung` neu ausführen;
kein Logo in Bericht und Prüfansicht (HTML); ein zweiter Doppelklick bei laufendem Programm öffnet ein zweites Fenster (nicht geprüft); ob das Paket in `voxwerk` umbenannt werden soll, ist eine Entscheidung des Nutzers.

### Logo in Berichten und Prüfansicht (14.11.2026)

Punkt 1 der offenen Liste. `als_html` setzt im Kopf jedes Berichts das Logo (96 x 96 PNG, rund 3 KB, **eingebettet** als `data:`-Bild: ein einzeln weitergegebener Bericht braucht keine Bilddatei) links neben die Überschrift, in einer Tabelle (`table.kopf`),
damit es im Browser und im `QTextBrowser` des Programms gleich aussieht. `ressourcen.logo_klein_png()` und `logo_daten_uri()` (einmal gebildet und gemerkt); `scripts/logo_erzeugen.py` schreibt `voxwerk_logo_96.png` mit. Dieselbe Funktion baut den
gespeicherten Bericht und die Prüfansicht. **Gemessen:** der Programm-Browser stellt das Bild dar (rund 490 dunkelblaue Pixel mehr als ohne Bild); Probebericht gerendert und angesehen. Tests: 6 in `tests/test_voxwerk.py` (`TestLogoImBericht`). **Volle Reihe: 4141 bestanden, 1 übersprungen.**
*[A]:* Die Tabellenspalten der Berichte stehen im `QTextBrowser` dicht ("Voxelkante1,33 mm"), weil er den Zellabstand des Stils nicht kennt; das war schon vorher so und ist nicht verändert. **Das Umbenennen des Pakets in `voxwerk` kommt später** (Entscheidung des Nutzers).
**Nebenfund (Sicherheit):** Ein Ordner `Discord/` (Skripte für den Discord-Server des Nutzers, aus einer anderen Sitzung) lag unversioniert im Projektordner und enthält in `setup_server.py` einen **Bot-Token im Klartext**. Er war nie in Git (0 Commits, kein Remote). Jetzt in `.gitignore`
und aus `ruff` ausgenommen (`extend-exclude`), damit ihn kein `git add .` mitnimmt. Der Ordner selbst ist unberührt. **Entscheidung des Nutzers: Er bleibt nur auf seinem PC** (lokal, nicht in Git, nicht hochladen).

### Läufe: schneller schreiben und einzelne Läufe löschen (14.11.2026)

Punkt 3 der offenen Liste (Nutzer: "ja"). **Schreiben:** `uebernimm_laeufe` teilt die Läufe des Arbeitsordners in *neu* (Name nicht in der Datei) und *geändert* (Name da, Größe oder CRC anders). Nur neue: `_haenge_laeufe_an`, die Datei wird roh kopiert und nur der
neue Eintrag angehängt (nichts wird neu komprimiert; `zipfile` schreibt das Inhaltsverzeichnis neu); Ersetzen der Datei wie zuvor atomar. Ist ein vorhandener Eintrag geändert: weiter vollständiges Neuschreiben (sonst gäbe es doppelte Namen).
**Gemessen (A/B am selben Tag, alte Fassung aus `git show HEAD` gegen die neue, zwei Runden, Läufe = Kopien von x-Achse `lauf_001`, je 4,1 MB):** 1 Lauf 0,27/0,28 s gegen 0,28/0,32 s (gleich); 5 Läufe 1,10/1,04 gegen 0,35/0,45 s; 10 Läufe 1,96/2,09 gegen 0,53/0,41 s;
**20 Läufe 4,64/4,06 gegen 0,66/0,82 s (rund -80 %)**. Prüfen ohne Änderung (0,26 bis 0,40 s bei 20 Läufen) und Öffnen auf einem frischen Rechner (2,5 bis 3,0 s) sind in beiden Fassungen gleich (Streuung, kein Unterschied; ein früherer Einzelwert von 0,23 s und 2,1 s war Rauschen).
Test `test_ein_neuer_lauf_kopiert_keinen_vorhandenen_eintrag_neu` zählt die Kopien (`_kopiere_eintrag`): vorher 6 neu kopierte Einträge (rot), nachher 0; Gegenprobe beim Ersetzen. **Löschen:** `loesche_lauf(projekt, nummer)`: Der Laufordner wird zuerst umbenannt (`lauf_NNN.loeschen`;
scheitert das, etwa wegen einer offenen Datei, hat sich nichts geändert), dann die Datei ohne den Lauf atomar neu geschrieben (scheitert das, kommt der Ordner zurück), zuletzt der umbenannte Ordner entfernt. Ein gelöschter Lauf kommt nicht zurück (weder im Arbeitsordner noch in der Datei; ein alter
Ordner `<Name>_ergebnisse` wird nur einmal übernommen). **Fenster:** Knopf "Lauf löschen ..." im Läufe-Dialog mit Rückfrage (nennt Lauf und Datum, "endgültig", und warnt vor einem im Laufordner liegenden STEP-Export, der mit verloren ginge, weil er nicht in der Projektdatei steht); der Dialog schließt sich, das Fenster löscht und öffnet ihn
mit der neuen Liste; wird das Ergebnis des gelöschten Laufs gerade angezeigt, fällt die Ansicht zurück (`_ergebnis_vergessen`, aus dem vorhandenen Zurücksetzen herausgezogen, damit es nur eine Fassung gibt). Übersetzungen ergänzt.
**Gemessen am echten Fall (Kopie von `x_achse_test.sopt`):** alter Ordner übernommen 4,1 MB; zweiter Lauf angehängt 0,35 s, Datei 8,3 MB; `lauf_001` gelöscht in 0,25 s, Datei 4,1 MB, keine `.loeschen`-Reste, der alte Ordner neben der Datei unverändert.
**Tests:** 4 für das Anhängen (inklusive Zähler und Gegenprobe), 9 für `loesche_lauf` (Datei und Arbeitsordner, Einstellungen unverändert, kein Wiederauferstehen auch auf einem anderen Rechner, unbekannter Lauf, Fehler lässt alles wie es war, Lauf nur im Arbeitsordner, Lauf nur in der Datei, Nummernvergabe, alter Ordner),
6 im Dialog, 4 im Fenster. **Volle Reihe: 4166 bestanden, 1 übersprungen.**
**Gefunden in meinen eigenen Tests:** `monkeypatch.undo()` setzte auch die Umgebungsvariablen der Fixture zurück, sodass ein Test auf den echten Arbeitsordner unter `%LOCALAPPDATA%` zeigte (nur gelesen, nichts geschrieben); jetzt `monkeypatch.context()`. Die Tests zum Anhängen unterschieden zuerst den alten vom neuen Weg nicht (gleiche Verschiebungen); erst der Zähler tut es.
*[A], nicht gemessen / nicht entschieden:* Läufe über 4,1 MB (bei 0,8 mm größer) und mehr als 20 Läufe; die Nummer eines gelöschten **letzten** Laufs wird wieder vergeben (Test hält es fest); das Anhängen verdoppelt kurz den Plattenbedarf (Kopie der Datei neben dem Original, bei 80 MB unkritisch); Löschen ist endgültig, es gibt keinen Papierkorb.

### Ein Projekt, ein Fenster (14.11.2026)

Anlass: Der Nutzer bestätigte, dass ein zweiter Doppelklick auf eine schon offene `.sopt` ein **zweites Fenster** öffnet; beide teilten sich Arbeitsordner und Läufe (zweites Öffnen entpackt neu, bei zwei Rechnungen gleiche Lauf-Nummer). **Jetzt:** `ui/qt/einzelinstanz.py`: Jedes Fenster mit offenem Projekt lauscht auf einem lokalen Kanal
(`QLocalServer`, benannte Pipe, Name aus dem aufgelösten Pfad ohne Groß-/Kleinschreibung, `voxwerk-projekt-<sha1[:16]>`). Ein neuer Start (`starte`) und das Öffnen im Fenster (`oeffne`) fragen zuerst per `Instanzwache.melde` nach: Antwortet jemand, kommt jenes Fenster nach vorn (`_nach_vorne`: wiederherstellen, `raise_`, `activateWindow`, Taskleiste blinkt),
und der neue Prozess beendet sich leise; das Öffnen im Fenster zeigt einen Hinweis. Andere Projekte öffnen eigene Fenster. Die Wache beginnt als Erstes im Konstruktor (vor dem langen Aufbau), wird nach jedem Öffnen/Speichern-unter auf das neue Projekt gesetzt und beim Schließen freigegeben.
**Gemessen (Fehlerbild und Lehre):** Wer schreibt und sofort trennt, verliert die Nachricht (Server sah eine Verbindung mit 0 Bytes); deshalb wartet `melde` auf die Bestätigung "ok". `waitForBytesWritten` ist falsch, wenn nichts mehr zu schreiben war (Normalfall), und darf nicht als Bedingung dienen; die Antwort kann schon vor dem Warten da sein.
Geprüft mit einem **echten zweiten Prozess** und der echten `app.exec()`-Schleife (Antwort `True`, Signal einmal ausgelöst). Tests: `tests/test_einzelinstanz.py` (21: Namen, Wache, Fenster, Start; die Zustellung mit Fremdprozess). Volle Reihe siehe unten.
*[A], nicht geprüft:* Ob Windows das Fenster beim echten Doppelklick wirklich in den Vordergrund holt (`AllowSetForegroundWindow` ist gesetzt, die Taskleiste blinkt sonst); zwei Prozesse, die in derselben Sekunde starten, können sich verpassen; im Test stürzte Qt ab, wenn eine offene, unbeantwortete Verbindung beim Beenden der Wache noch bestand und ein Folgetest eine Ereignisschleife startete (Test beendet die Verbindung jetzt vorher; im Programm schließt `_schliesse` offene Verbindungen).
**Volle Reihe: 4187 bestanden, 1 übersprungen.**

### Brücke rückwärts: Nachmessung auf weiteren Fällen (15.11.2026)

Auftrag des Nutzers: die offenen [A] zur Brücke messen. **Gemessen** (Rückwärtsweg der Entwurfskette mit 3 Adjungierten, Stand vor der Änderung = Worktree 6bf08a8 gegen jetzt, abwechselnd, je zwei Runden, Bestwert; Zufallsentwurf oder scharfer 0/1-Entwurf; Skripte im Sitzungsordner):
Winkel 57.288 El, L10/45°: 1,552 -> 1,253 s (-19,3 %), scharf 1,527 -> 1,225 s (-19,8 %); L3: 0,149 -> 0,145 s (-2,7 %); L20: 6,849 -> 4,716 s (-31,2 %); 30°: 1,499 -> 1,218 s (-18,7 %); 60°: 1,531 -> 1,244 s (-18,7 %); x-Achse 1,33 mm scharf 0,475 -> 0,382 s (-19,7 %);
**Test 1** 2 mm (46.800 El) 0,178 -> 0,155 s (-13,0 %), scharf 0,177 -> 0,154 s (-12,8 %); **Test 1 1 mm (318.087 El) 6,641 -> 4,191 s (-36,9 %)**. Vorwärts unverändert (0,007 bis 0,19 s). Der Gewinn wächst mit Brückenlänge und Größe, bei sehr kurzen Brücken ist er klein; scharf gegen zufällig macht keinen Unterschied.
*[A]:* ganze Optimierungsläufe (hier nur die Filterkette); der Anteil an der Iteration folgt aus dem früheren Profil (Winkel: rund 1,8 von 4,4 s je Iteration im Brückenrückwärtsweg, jetzt rund 0,3 s weniger, also etwa 7 %), nicht aus einem neuen Lauf.

### Umbenennung des Pakets in `voxwerk` (15.11.2026)

Auf Freigabe des Nutzers ("Dann los", Rückfrage mit "Ja, umbenennen"). `src/strukturoptimierer` -> `src/voxwerk` (`git mv`, Verlauf bleibt), Distribution, Befehl und alle Importe in `src/`, `tests/`, `scripts/`, `spikes/`, `pyproject.toml` (331 Dateien); `README.md`, `CLAUDE.md`, `docs/konzept.md` (Ordnerbaum) und `docs/materialien_und_profile.md` nur dort, wo Paket oder Befehl gemeint sind.
**Absichtlich unverändert:** die Ordner für Nutzerdaten (`%APPDATA%\strukturoptimierer\materials`, `~/.config/strukturoptimierer`, `%LOCALAPPDATA%\strukturoptimierer\arbeit` und `\fehler`), der Einstellungsschlüssel `Strukturoptimierer/Oberflaeche`, die Umgebungsvariable `STRUKTUROPTIMIERER_ARBEIT` und der Projektordner `E:\Projekte\strukturoptimierer`
(sonst verlöre der Nutzer eigene Profile, zuletzt geöffnete Projekte, Einstellungen und zwischengespeicherte Läufe); Verlaufstexte (`arbeitsstand.md`, `befunde.md`, `aufraeumliste.md`, `verworfen_und_nicht_gebaut.md`, Archiv) nennen weiter den alten Namen, weil sie beschreiben, was damals war.
Neu installiert (`pip install -e ".[export,test]" --no-deps`, die alte Distribution entfernt), **Dateizuordnung neu eingetragen** (`python -m voxwerk dateizuordnung`; der alte Eintrag rief `-m strukturoptimierer` auf). **Volle Reihe: 4187 bestanden, 1 übersprungen;** `ruff check` und `ruff format --check` sauber (11 Importreihenfolgen nach dem Wechsel von ruff sortiert).
*[A], nicht geprüft:* ein echter Doppelklick nach der Umbenennung; die Umgebung `so_pardiso_venv` im Temp-Ordner hat noch eine alte Installation (Spikes dort laufen erst nach `pip install -e .` wieder); Skripte und Befehlszeilen des Nutzers, die `strukturoptimierer ...` aufrufen, müssen auf `voxwerk ...` umgestellt werden (der Befehl heißt jetzt `voxwerk`).

### Bedienung der 3D-Ansicht: Maus und Tasten, einstellbar (15.11.2026)

Wunsch des Nutzers. **Maus (Vorgabe):** Mausrad gedrückt = Bauteil verschieben, **Doppelklick aufs Mausrad = Bauteil ganz ins Bild** (`reset_camera`, Blickrichtung bleibt), rechte Taste = drehen, Rad = zoomen, linke Taste markiert nur (nicht belegbar). Die frühere Tabelle in `kamera.py` nannte "Strg + Mausrad = schieben"; das gab es im Code nie, jetzt ist es berichtigt.
**Tasten (Vorgabe):** 1 vorn, 2 oben, 3 rechts, F Kraft, L Lager, Z geschützter Bereich; zusätzlich Pos1 = ins Bild (von mir ergänzt, änderbar). **Einstellungen:** Abschnitt "Tasten und Maus in der 3D-Ansicht": je Aktion ein Tastenfeld (auch Kombinationen wie Strg+L; leer = keine Taste; doppelt belegte Taste sperrt OK und nennt beide Aktionen),
je Mausplatz (Mausrad drücken, Mausrad doppelklicken, rechte Taste drücken, rechte Taste doppelklicken) eine Aktion aus der Liste, die dort Sinn ergibt (Ziehen: verschieben/drehen/nichts; Doppelklick: ins Bild, drei Ansichten, nichts), Knopf "Auf die Vorgaben zurücksetzen". Gemerkt in der Qt-Ablage (`tastenkuerzel/…`, `maus/…`), nicht im Projekt.
Neu: `ui/tastenkuerzel.py` (Belegung ohne Qt, geprüft), `ui/qt/kamera.py` (belegbarer Stil; Doppelklick selbst erkannt nach Zeit 0,4 s und Ort 5 px, zusätzlich wenn Qt ihn meldet), Fenster (`_kuerzel_anwenden`, `_kuerzel_setzen`, `_maus_setzen`, `_ansicht_vorn/oben/rechts`, `_kamera_home`).
**Gemessen:** echte Tastendrücke am Fenster (`QTest`): L, F, nach Umbelegung Strg+Umschalt+Z. **Fund beim Testen:** Die Beobachter des Stils und der Rückruf des Fensters hielten ihren Besitzer fest und ließen Zyklenmüll zurück, den `tests/test_speicher_zyklen.py` fand; jetzt schwache Verweise (Müll 24 -> 0 Objekte). Tests: `tests/test_ansicht_bedienung.py` (47).
**Volle Reihe: 4234 bestanden, 1 übersprungen.** *[A], nicht geprüft:* Doppelklick und Verschieben mit echter Maus im offenen Programm (die Ereignisse sind nur simuliert); ob Strg/Umschalt als Zusatz zu Mausaktionen gewünscht ist (nicht gebaut); die Blickrichtungen 1/2/3 ("vorn" = Blick entlang y, "oben" = entlang z, "rechts" = entlang x) habe ich nicht am Bild geprüft.

### Beispiele x-Achse: Sacklöcher (15.11.2026)

Der Nutzer sah, dass die Zonenkörper der 4-mm-Bohrungen durch das ganze Bauteil liefen. **Ursache:** meine handgeschriebenen Zonen in `examples/x_achse_test.yaml` und `x_achse_lastarten.yaml` (Länge 20 mm); im STEP sind diese fünf Bohrungen Sacklöcher von 10 mm (gemessen mit OCP: Zylinderflächen r = 2 mm, y = 0 bis 10), nur die beiden 5-mm-Lagerbohrungen gehen durch. Korrigiert auf Mittelpunkt y = 5, Länge 10 (Zonen und Lastzylinder). Die Auswahl per Klick misst die Länge selbst aus der Fläche (`flaechen.py`) und war nicht betroffen. Das Projekt `x_achse_test.sopt` des Nutzers enthält noch die alten Zonen.

### Mehrere Lastfälle: Teilen der Faktorisierung geprüft (15.11.2026)

Roadmap-Punkt "Mehrere Lastfälle sind der Normalfall". **Gemessen** (cProfile, `x_achse_lastarten`, 60 Iterationen, 60.984 Elemente, ohne Nachweis): `faktorisieren` 133 Aufrufe, davon 124 aus `_zustand` (eine je Auswertung, alle Lastfälle darin), 8 aus `loese_mehrere` (`pruefe_festigkeit` 6, `spannungsbild` 2; je Stufe eine Faktorisierung für alle Lastfälle), 1 aus der Nachrechnung. Das Teilen ist also überall gebaut, es gibt nichts zu holen; die Annahme aus der Prüfung des Kimi-Funds (12.11.) war am Code schon damals überholt oder ist inzwischen behoben.
Der volle Entwurfsraum löst mit dem Mehrgitter in 0,8 s je Lastfall (12 Iterationen, Residuum 1e-9).
**Nebenfund:** Bei einem **nach 10 Iterationen abgebrochenen** Lauf (halb optimiert, drei lose Teile) fiel der Mehrgitterlöser in der Festigkeitsprüfung und im Spannungsbild auf AMG zurück (`_rueckfall`), und das kostete rund 680 s (je rund 340 s) gegen 35 s für die ganze Optimierung; beim 60-Iterationen-Lauf trat kein Rückfall auf. *[A], nicht untersucht:* Warum der Rückfall dort so lange dauert und ob eine Zeitgrenze oder eine Warnung nötig ist; ein unerklärter Ausreißer: `lies_step_koerper` 520 s im 60-Iterationen-Lauf gegen 40 s im 10-Iterationen-Lauf (ein Aufruf, unter cProfile, Ursache unbekannt, nicht wiederholt).

### Zeit nach der Schleife: Brückenprüfung am Netz schneller (15.11.2026)

**Gemessen, vorher** (Zeitleiste eines Laufs ohne Profiler, Test 1, 25 Iterationen, 109.427 mm^3 Netz, `--kein-nachweis`): Optimierung 52 s, Nachbearbeitung 9 s, **Netzprüfung 122,7 s**, Festigkeitsprüfung 11 s, voller Entwurfsraum 8 s, Schreiben 8 s, zusammen **214,6 s**; die Netzprüfung war mehr als die ganze Optimierung. Einzeln: `pruefe_bruecken` 123,8 s, `miss_am_netz` 3,8 s.
Im Profil: 88 % von `pruefe_bruecken` in `_offene_enden` (Testlinien je Winkel einzeln geschnitten, Abstand je Linienende einzeln), dazu 17,4 s im Abstand zur Stütze (Puffer der ganzen Schichtfläche in einer Bisektion).
**Geändert** (`manufacturing/brueckenpruefung.py`): (1) `_enden_der_testlinien` schneidet alle Linien eines Winkels in einem Aufruf (`shapely` 2) und dreht nur die Endpunkte (gleiche Drehung samt Rundung wie `affinity.rotate`); (2) `_zaehle_in_der_luft` fragt "im Puffer um die Stütze" an einer **einmal gebildeten, vorbereiteten** Pufferfläche (dieselbe wie für "rundum verankert?"), statt je Ende einen Abstand;
(3) `_offene_enden` rechnet bei rundum verankerter Fläche nur die eine Richtung (vorher alle zwölf) und bricht sonst bei null offenen Enden ab; (4) `_abstand_zur_stuetze` puffert nur den Ausschnitt der Stütze um das Teil (`clip_by_rect`, Umschlag des Teils plus Radius). Die alten Hilfsfunktionen `_testlinien` und `_enden_in_der_luft` entfallen.
**Gemessen, nachher:** `pruefe_bruecken` am selben Netz **121,9 -> 22,9 s (-81 %)**; **ganzer Lauf 214,6 -> 119,8 s (-44 %)**, Netzprüfung 122,7 -> 23,5 s. **Gleichheit:** am echten Netz alle 6 Meldungen, Schichtzahl und ungestützte Fläche Feld für Feld gleich (der Gesamtvergleich der Objekte meldete "ungleich", weil die alte Fassung als eigenes Modul geladen war und ihre Klasse `Meldung` eine andere ist).
Tests: `tests/test_brueckenpruefung_enden_gleich.py` (11): eingefrorene alte Fassung als Maßstab, offene Enden und Abstand zur Stütze in 40 bzw. 60 zufälligen Flächen (Rechtecke, Scheiben, Löcher; leere, volle, einseitige, beidseitige und zufällige Stütze) gleich, je Winkel gleich, leere Stütze, ganze Brücke (Pfeiler und Platte: 1 Meldung, 19,28 mm wie vorher). **Volle Reihe: 4243 bestanden, 1 übersprungen.**
*[A], nicht gemessen:* andere Bauteile (Winkel, x-Achse) und feinere Netze; der Rest der 22,9 s (Schnitt der Testlinien mit der Fläche rund 18 s unter dem Profiler, `_schichtpolygone`); `miss_am_netz` (3,8 s) unverändert; die Festigkeitsprüfung und das Schreiben (zusammen etwa 28 s) sind jetzt die größten Posten nach der Optimierung.
Ein früherer Verdacht ist **widerlegt**: `lies_step_koerper` kostet ohne Profiler 0,01 bis 0,65 s; die 40 bis 520 s im Profil kamen vom Profiler (Zuordnung der C++-Aufrufe), nicht vom Programm.

## AMG-Rückfall: Abbruch bei Stillstand und Lagerprüfung je Teil (15.11.2026)

**Anlass.** Bei einem nach 10 Iterationen abgebrochenen Lauf von `x_achse_lastarten` (60.984 Elemente, 203.205 Freiheitsgrade) fiel der Mehrgitterlöser (Grund „Residuum“) auf AMG zurück; der rechnete 2000 Iterationen, **337 s**, und scheiterte bei 9,5e11.

**Gemessen.** Das AMG-Residuum fällt bis Iteration 30 auf 2e-3 und steigt danach stetig (7e-3 bei 110, 2e-1 bei 270, 2 bei 400). Ursache des schlecht gestellten Systems: eine Wand um die rechte Bohrung, die nur an einer Feder in z (`steifigkeit_N_mm: [0,0,5000]`) hing. Drei weiche Starrkörpermoden (Eigenwert 1e-6 gegen 1e-2 beim nächsten). `tragende_elemente` prüfte bisher nur „berührt einen Lagerknoten“.

**Änderungen.**
1. `AmgLoeser`: Abbruch, wenn das beste Residuum seit `max(STAGNATIONSFENSTER, n/4)` Iterationen nicht unterboten wurde (`STAGNATIONSFENSTER = 50`, interne Programmkonstante). Derselbe Fehlertyp (`RuntimeError`), Aufrufer unverändert.
2. `tragende_elemente`: Ein Teil zählt nur als tragend, wenn seine gestützten Freiheitsgrade alle sechs Starrkörperbewegungen sperren (Rang 6 per SVD, `RANG_TOLERANZ = 1e-6`; Federn zählen nach Richtung). Ausnahme: ein labiles Teil, das eine angreifende Flächenlast berührt, bleibt (z. B. Zugstab nur in z gelagert und belastet: singulär, aber lösbar).

**Zeiten (Vorher → Nachher).** `pruefe_festigkeit` 344,8 → 23,2 s ohne Rückfall; `spannungsbild` ca. 345 → 15,7 s.

**Tests.** `tests/test_amg_aussichtslos.py` (6) und `TestDasLagerHaeltAlleStarrkoerperbewegungen` in `tests/test_zusammenhang.py`. Gesamt: 4257 bestanden, 1 übersprungen; ruff sauber.

**Angenommen / offen.** Volumenlasten zählen im Test „belastet“ nicht mit (dokumentierte Einschränkung). Die 50 Iterationen sind aus einem Fall gemessen, nicht aus mehreren.

## Isotroper Modus, Stufe 1: Konfiguration, Material, Aufbau, Filter, FDM-Teile entfernt (15.11.2026)

Vorschlag und Entscheidungen: `docs/vorschlag_isotrop.md`. Nutzer (15.11.2026): isotroper Modus = Nicht-FDM-Modus,
von Mises als Kriterium (Stufe 2), Konfigurationsformat Version 2. **Mindestdicke gibt es im isotropen Modus nicht
mehr** („gehört zum Drucken“): Die frühere Absicht „ein Feld Mindestmaß in mm“ (Vorschlag) ist damit überholt; der
Filter rechnet allein mit der Rechenuntergrenze von 3 Voxelkanten.

**Gebaut (Tests zuerst, `tests/test_isotrop_stufe1.py`, 47 Tests).**
- **Format.** `version: 2` verlangt `modus: fdm | isotrop`. `version: 1` hat das Feld nicht, gilt als FDM und ist
  weiter lesbar; `modus` in Version 1 und Version 3 sind Fehler. Isotrop: Abschnitt `druck` verboten, es gibt keinen
  Abschnitt für Mindestmaße (jedes Feld dazu ist ein „unbekanntes Feld“).
- **Material.** `typ: isotrop` mit `E_MPa`, `nu`, `streckgrenze_MPa`, `dichte_t_mm3`. Steifigkeit im Grenzfall
  E3 = E1, nu13 = nu12, G13 = E / (2 (1 + nu)). Ein isotropes Profil im FDM-Modus und umgekehrt bricht ab.
  `Werkstoffprofil.streckgrenze_MPa` / `ist_isotrop`; `schreibe_profil` schreibt `typ: isotrop` zurück.
- **Aufgabe.** `DruckerVorgaben.ohne_druck(h)` (neutral: Support aus, keine Brücke, Winkel 90°, Mindestdicke aus,
  Schichthöhe = Voxelkante), `isotrop=True`. Keine Drehung: waagerechte Ebene an der Unterkante, nur Verschiebung in z
  (`MODELLLAGE`). Ein Bauteil bei z = 40 mm ist kein Fehler.
- **Filter.** `filterradien(drucker, h)` liefert R_z = R_xy im isotropen Modus (FDM: R_z = 1,5 h wie bisher); keine
  Überhangstufe in der Kette.
- **Ausgaben ohne FDM-Teile.** Konsole, Gesamturteil und Bericht des isotropen Modus enthalten keine Bauteillage,
  Mindestdicke, Brücken- und Überhangprüfung, Fertigungsmessung, b1n (läuft dort nicht, `mindestgroesse_robust=False`),
  Drucker-Hinweis bei den Zugproben („vom eigenen Werkstoff“). Test: ganzer Lauf, Konsole und Bericht frei von
  „Mindestdicke, Bauteillage, Druckrichtung, Bettfläche, Überhang, Brücke, b1n, Drucker, Support“.
- **Schreiben.** `als_yaml` schreibt `modus` ab Version 2, bei isotrop ohne `druck`.

**Gemessen.** Ein kurzer Lauf (15 Iterationen) trifft das Ziel; `voxwerk rechne` läuft für eine isotrope Konfiguration
von der Datei bis zum Bericht durch (Balken 60 x 20 x 10 mm, 20 Iterationen, Urteil „bestanden“, 5 statt 6 Prüfungen).
Auf dem kleineren Prüfkörper (24 x 14 x 6 mm) scheiterte die Festigkeitsprüfung nach Wegfall von b1n an „kein Element
nach Ausnehmen der Lasteinleitungszone“: Geometrie zu klein für Zone und Auswahl, kein Fehler des Modus.

**Entscheidung, die ich getroffen habe und die Sie ändern können:** Speichern **behält die Version der Datei**. Eine
Version-1-Datei bleibt beim Speichern Version 1; die Wahl des Modus in der Oberfläche (Stufe 3) schreibt Version 2.

**Angenommen / noch nicht gemacht.**
- Festigkeit: die fünf FDM-Moden sind **vorläufig** aus der Streckgrenze gefüllt (Xt = Xc = Zt = Zc = Re,
  S = Re / sqrt(3)) [A]. Im Ergebnis steht noch „führende Mode: Zug in der Schichtebene (Xt)“. Stufe 2 ersetzt das
  durch von Mises.
- Dass b1n im isotropen Modus ausbleibt, ist eine Folge von „keine Mindestdicke“; ob die Form dadurch gröber
  grau bleibt (Grauanteil), ist **nicht gemessen**.
- Der Bericht sagt an einigen Stellen noch „gedruckt“ (Netz „was gedruckt wird“, Abstand zum „gedruckten Bauteil“). Stufe 3.
- Oberfläche, Projektdatei (.sopt) und Bibliothek kennen den Modus noch nicht; ein mitgeliefertes isotropes Profil
  (z. B. Baustahl) fehlt bewusst, damit es in der FDM-Oberfläche nicht erscheint.
- Keine Laufzeitmessung gegen FDM (Stufe 4).

## Isotroper Modus, Stufe 2: von Mises (15.11.2026)

Nutzer (15.11.2026): „von Mises, ein Kennwert“. Tests zuerst: `tests/test_von_mises.py` (26 Tests).

**Gebaut.**
- `Festigkeiten.von_mises` (isotropes Profil: gesetzt; alle fünf Werte stehen auf der Streckgrenze, S = Re / sqrt(3),
  nur zur Anzeige). Eine Mode `von_mises`; `moden_von(festigkeit)` liefert die Modenliste (FDM: fünf, isotrop: eine).
- **Hartes Kriterium** (`versagensmoden`): sigma_v / Re, Form (n, 1). **Geglättet** (Schleife):
  sqrt(sigma_v^2 + eps^2) / Re mit eps = 1e-3 Re: nach oben abgerundet um höchstens eps / Re, am spannungsfreien
  Element 1e-3 statt 0. Ableitung geschlossen. Die Bedingung G_k (P-Norm, adaptive Normierung) blieb unverändert:
  sie rechnet über eine Spalte statt fünf.
- **Eine Herleitung, eine Stelle:** `von_mises_quadrat` / `_ableitung` in `strength/versagen.py`; das Spannungsbild
  (`spannungsbild.von_mises`) benutzt sie jetzt auch (vorher eine zweite Herleitung).
- **Ausgaben:** Bericht und Konsole sagen „Kriterium: Vergleichsspannung nach von Mises (Streckgrenze)“; die Zeile
  „mit Wechselwirkung“ entfällt (Von Mises überlagert schon). Die Modellannahmen im isotropen Bericht und in der
  Prüfansicht: „homogen, isotrop, linear elastisch“ und „von Mises, eine Mode (duktile Werkstoffe)“ statt
  transversal isotrop / fünf Moden.

**Gemessen (Tests).** Einachsiger Zug = sigma / Re, reiner Schub = sqrt(3) tau / Re, allseitiger Druck = 0,
Übereinstimmung mit der Formel über die Hauptspannungen (eigene Eigenwertrechnung), Drehinvarianz, Schranke der
Glättung, Gradient der Mode und der ganzen Bedingung gegen den Differenzenquotienten (auch am spannungsfreien
Element), Zugblock im FE-Modell: Auslastung = SF * sigma0 / Re auf sechs Stellen.

**Nicht gemacht, bewusst.** Vergleich gegen CalculiX: von Mises ist eine geschlossene Formel auf dem Spannungstensor;
der Spannungstensor selbst ist im isotropen Grenzfall gegen CalculiX schon geprüft (M1/M4). Ein neuer Vergleich
würde den FE-Teil prüfen, nicht das Kriterium. Falls Sie ihn trotzdem wollen, sagen Sie es.

**Angenommen / offen.**
- Von Mises gilt für duktile Werkstoffe; für Guss wäre Hauptspannung/Mohr-Coulomb nötig (v2.md, Entscheidung 2;
  der Nutzer hat nur von Mises gewählt).
- Das Mindestmaß der Hohlraum-/Stegbreite im Ergebnis wird im isotropen Modus nicht geprüft (keine Mindestdicke).
- Die Streuung des Werkstoffs (niedrig/mittel/hoch) ist bei isotropen Profilen null; der Bereich der Auslastung ist
  deshalb eine Zahl, nicht ein Band. Ob das für Metall ausreicht, ist offen.

## Isotroper Modus, Stufe 3: Oberfläche, Projektdatei, Profile (15.11.2026)

Tests zuerst: `tests/test_isotrop_stufe3_modell.py` (17), `..._fenster.py` (16), `..._projekt.py` (4).

**Gebaut.**
- **Modell ohne Qt.** `entwurf_aus_modell(..., modus="isotrop")` (Version 2, neutrale Vorgaben, kein Bett, Voxelkante aus
  der dünnsten Richtung / 8 und dem freien Speicher, `voxelgroesse_isotrop`); `wechsle_modus(konfiguration, modus)`
  führt eine Konfiguration in den anderen Modus über, **Lager, Kräfte, Zonen und Ziel bleiben** (CAD-Koordinaten),
  Material und Druckeinstellungen werden getauscht. `profilnamen_aus_quellen(quellen, isotrop=...)` zeigt je Modus nur
  die passenden Profile.
- **Fenster.** Feld „Modus“ (FDM-Druck / Isotrop) als erste Zeile der Optimierung. Im isotropen Modus ist der Bereich
  „Drucker“ weg (Bauteillage, Maschine, Schichthöhe, Support, Brücken, Mindestdicke), „Bettfläche markieren“ sagt, dass
  es sie nicht gibt, die Kopfzeile nennt keine Lage, das Materialmenü zeigt nur isotrope Profile. `aktuelle_konfiguration`
  gibt Modus, neutrale Vorgaben und `MODELLLAGE` zurück. Neues Projekt aus Modell beginnt immer als FDM; der Wechsel geht
  über das Modusfeld (ohne eigene Rückfrage, damit der Ablauf gleich bleibt).
- **Materialdialog.** `IsotropMaterialDialog`: E, nu, Streckgrenze, Dichte (g/cm³), Sicherheitsfaktor; das Profil entsteht
  über dieselbe Prüfung wie beim Lesen (`profil_aus_daten`).
- **Projektdatei (.sopt).** `Projektdaten.modus`; ein isotropes Projekt packt, öffnet und vergleicht sich (Material gegen
  die Bibliothek); der Vergleich mit der Maschinenbibliothek entfällt im isotropen Modus. Das Format der Datei selbst
  bleibt (`maschine.yaml` trägt die neutralen Vorgaben).
- **Profile und Beispiel.** `generisch_stahl_s235.yaml` (Re 235 MPa) und `generisch_aluminium_6061_t6.yaml` (Re 240 MPa),
  beide Richtwerte, Sicherheitsfaktor 1,5 als Annahme [A], nicht gemessen. `examples/isotrop_kragarm.yaml` (dasselbe Teil
  wie `test1_kragarm`, Stahl).

**Nicht gemacht / offen.**
- Ich habe die Oberfläche **nicht von Hand angeklickt**: Es gibt nur Tests ohne Klicken (Felder, Konfiguration, Dialog).
  Aussehen, Reihenfolge und Wirkung des Modusfelds müssen Sie ansehen.
- Der Dialog für „Neu aus 3D-Modell“ fragt den Modus nicht; neue Projekte beginnen als FDM.
- Das Materialmenü zeigt im Fenster noch die Felder „Hersteller“ und „Material“ (Klasse) wie bei FDM; Hersteller
  „Generisch“, Klasse „Stahl“/„Aluminium“ sind gesetzt.
- Prüfansicht (vor dem Lauf): die Annahmen sind isotrop; andere FDM-Abschnitte der Prüfansicht (Fertigung) sind nicht
  geprüft.
- Englische Texte: fünf neue Texte ergänzt; die Auswahlfelder des Modus sind nicht übersetzt.

## Isotroper Modus, Stufe 4: Zeitmessung gegen FDM (15.11.2026)

**Messung.** Dasselbe Teil (`examples/test1_kragarm.yaml` gegen `examples/isotrop_kragarm.yaml`, 150 x 25 x 75 mm,
Voxelkante 2 mm, 46.800 Elemente), je 80 Iterationen, **ganzer Lauf** über `rechne_projekt` mit Zeitstempel an jeder
Protokollzeile (Skript im Scratchpad, am Programm nichts geändert). Beide Läufe nacheinander auf demselben Rechner;
ob nebenher etwas anderes rechnete, ist nicht kontrolliert (der Nutzer hat zwischendurch selbst optimiert).

| Phase | isotrop | FDM |
|---|---|---|
| Iterationen (80) | 163 s (1,9 bis 2,0 s je Iteration) | 188 s (rund 2,4 s je Iteration; b1n ab Iteration 51) |
| Nachbearbeitung (Netz) | 8 s | 8 s |
| Festigkeitsprüfung am Ergebnis | 20 s | 30 s |
| **Nachweis am fertigen Netz** (zwei Rechnungen) | **852 s (81 %)** | **803 s (76 %)** |
| davon 1. Rechnung (Nachweis) / 2. Rechnung (Spannung am Original) | 439 s / 396 s | 356 s / 442 s |
| **Ganzer Lauf** | **1047 s** | **1054 s** |

**Befund.** Die Optimierung selbst ist bei diesem Teil nur 16 bis 18 % des Laufs. Der isotrope Modus macht die
Iterationen um rund 13 bis 20 % schneller (Überhangfilter, b1n und Brückenterm entfallen), spart im Ganzen aber
nichts, weil der **Nachweis am fertigen Netz** (fTetWild-Vernetzung und zwei Tetraeder-Rechnungen mit 148.565
bzw. 142.667 Tetraedern, iterativ mit AMG-CG, 69 bis 108 Iterationen) in beiden Modi gleich ist und den Lauf
bestimmt. Das ist die Antwort auf „es dauert fast genau so lange“: richtig geschätzt.

**Nicht gemessen:** Wie sich die 400 s je Rechnung auf Vernetzung (fTetWild) und Lösung (CG) aufteilen; das Protokoll
trennt sie nicht. Das ist der nächste Schritt, bevor etwas geändert wird (Regel: erst messen).

**Beobachtung (nicht gemessen, nur gesehen):** Die Festigkeitsprüfung am Ergebnis rechnet drei Materialwerte (niedrig,
mittel, hoch); bei isotropen Profilen sind sie gleich (keine Streuung), die drei Rechnungen sind dort dieselbe.

### Stufe 4, Nachtrag: wo die Zeit im Nachweis am Netz liegt (15.11.2026, gemessen)

`nachweis_am_netz` an `ergebnis.stl` des isotropen Laufs (143.699 Tetraeder, 643.674 Freiheitsgrade), Zeit je Schritt
(Wanduhr, Skript im Scratchpad, am Programm nichts geändert):

| Schritt | Zeit | Anteil |
|---|---|---|
| **fTetWild vernetzen** | **367 s** | **71 %** |
| Zusammenbau der Steifigkeitsmatrix (`steifigkeitsmatrix`) | 65 s | 13 % |
| Lösen (AMG-Aufbau 15 s + CG 63 s, 98 Iterationen) | 78 s | 15 % |
| Spannungen, Glättung, Rest | 6 s | 1 % |
| **Gesamt** | **519 s** | |

Der Lauf macht das **zweimal** (Nachweis am optimierten Teil und „Spannung am Original“), also rund 740 s Vernetzung
von rund 1050 s Laufzeit.

**fTetWild nutzt kaum Kerne:** CPU-Zeit zu Wanduhr 1,21 bei 12 logischen Kernen (gemessen mit Kante 5 mm).
**Die Vernetzungszeit hängt kaum an der Elementzahl:** Kante 5 mm gibt 25.975 Tetraeder und braucht 281 s; Kante 2 mm
gibt 143.699 und braucht 367 s. Die Haut (26.274 Dreiecke, mittlere Kante 2,6 mm) ist nicht groß.
Vermutung (nicht gemessen): feste Kosten der Vorverarbeitung und der Optimierung (`optimize`, 80 Iterationen).

### Stufe 4, Nachtrag: fTetWild-Einstellungen und Gmsh gemessen (15.11.2026)

Alle Messungen an der Haut des fertigen Ergebnisses (isotrop: 26.274 Dreiecke; FDM: `test1_kragarm`), Kante 2 mm, Skripte im
Scratchpad, am Programm nichts geändert. **Mehrere Läufe liefen gleichzeitig; die Zeiten sind dadurch etwa 20 % länger als
einzeln** (Grundeinstellung einzeln 367 s, im Parallellauf 454 s).

**fTetWild-Parameter (nur Vernetzung, isotrope Haut, parallel):** Grundeinstellung 454 s; `num_opt_iter=20` 415 s;
`epsilon=5e-3` 415 s; `coarsen` 423 s; `stop_energy=50` 397 s; ohne `optimize` 517 s und 1,76 Mio. Tetraeder; bereinigte
Haut 367 s (keine Wirkung, die Haut war schon sauber). **Nur `simplify=True` hilft: 165 s** bei gleicher Tetraederzahl und
gleichem Volumen.

**Nachweis ganz, mit und ohne `simplify`:**

| Teil | Variante | Läufe | Zeit | Nachgiebigkeit | Auslastung |
|---|---|---|---|---|---|
| isotrop | ohne | 1 | 625 s (parallel) | 0,11720 | 0,004815 |
| isotrop | mit | 2 | 308 bis 316 s | 0,11701 / 0,11727 | 0,004807 / 0,004835 |
| FDM | ohne | 3 | 389 bis 444 s | 7,790 bis 7,820 | 0,03639 bis 0,03680 |
| FDM | mit | 3 | 222 bis 302 s | 7,792 bis 7,834 | 0,03559 bis 0,03593 |

Zeit: rund 40 bis 50 % weniger. Nachgiebigkeit: gleich (0,1 %). **Auslastung beim FDM-Teil mit `simplify` im Mittel 2,0 %
niedriger, die Bereiche überlappen nicht** (die unsichere Richtung); beim isotropen Teil (nur 2 Läufe) nicht zu sehen.
Stichprobe: drei Läufe je Variante, ein Teil mit drei Läufen, eins mit ein bis zwei.

**Gmsh statt fTetWild (derselbe Nachweis, Haut des fertigen Ergebnisses, Kante 2 mm, Adapter aus `spikes/`):** unbrauchbar.
Vernetzen 199 s (isotrop) und 141 s (FDM); 77.503 und 64.859 Tetraeder; **kleinste Güte 0,000, 14,3 % bzw. 8,0 % der
Elemente unter 0,1** (fTetWild: kein Element unter 0,1). Die FE-Rechnung scheitert: isotrop mit NaN („array must not
contain infs or NaNs“, Tetraeder ohne Volumen), FDM ohne Konvergenz (Residuum 119 nach 155 Schritten). Gmsh ist hier weder
schneller als fTetWild mit `simplify` noch brauchbar. Nicht geprüft: Gmsh mit Gütesteigerung (`Mesh.Optimize`) oder Netgen.

### Stufe 4, Nachtrag: Hülle bei `simplify` (FDM-Teil `test1_kragarm`, Nachweis ganz, 15.11.2026)

Je drei Nachweise gleichzeitig (Zeiten damit vergleichbar nur innerhalb derselben Gruppe von drei).

| Einstellung | Läufe | Zeit | Nachgiebigkeit (Mittel) | Auslastung (Mittel, Bereich) |
|---|---|---|---|---|
| ohne `simplify` (heute) | 3 | 389 bis 444 s | 7,804 | 0,03653 (0,03639 bis 0,03680) |
| `simplify`, Hülle 1e-3 | 3 | 222 bis 302 s | 7,814 | 0,03578 (0,03559 bis 0,03593), **−2,0 %** |
| `simplify`, Hülle 5e-4 | 4 | 387 bis 477 s | 7,796 | 0,03630 (0,03605 bis 0,03647), −0,6 % |
| `simplify`, Hülle 2,5e-4 | 1 | 454 s | 7,789 | 0,03615 |
| `simplify`, Hülle 1e-4 | 1 | 825 s | 7,824 | 0,03617 |

**Befund:** Die Hülle verbessert die Auslastung (−2,0 % auf −0,6 %), **nimmt aber den Zeitgewinn mit**: Bei 5e-4 dauert der
Nachweis so lange wie ohne `simplify` (rund 470 s gegen 444 s bei gleicher Last). Ein Vorteil gegenüber heute bleibt bei
dieser Hülle nicht; Zeitgewinn und Abweichung gehören zusammen. Engere Hüllen (2,5e-4, 1e-4) sind langsamer als heute.
Stichprobe klein (ein Teil, ein bis vier Läufe je Einstellung, Streuung der Läufe ohne `simplify` rund 1 %).

### Stufe 4, gebaut: Zwischenspeicher für das Spannungsfeld des Originals (15.11.2026)

`validation/netzspeicher.py`, eingebunden in `projekt._schreibe_netzspannung`. Das Original (voll gefüllter Bauraum,
„Spannung am Original“) hängt nicht vom Optimierungsergebnis ab und wird beim zweiten Lauf am selben Teil mit denselben
Lagern und Lasten aus `%LOCALAPPDATA%\voxwerk\zwischenspeicher\netzspannung` geladen statt neu gerechnet. Schlüssel:
SHA-256 über Bauteil- und Markerdatei-Inhalt, Lager, Federn, Symmetrie, Kräfte, Schwer- und Fliehkraft, Voxel- und
Netzkante, Steifigkeit und Dichte, Bettfläche, fTetWild-Einstellungen und -Version, `VERSION`; **nicht** Ziel,
Iterationen, `druck`, Sicherheitsfaktor, Festigkeiten, geschützte Zonen, Glättung, Dateiname. Beschädigte oder nicht
lesbare Einträge gelten als nicht da; es bleiben die 8 jüngsten.

Tests zuerst: `tests/test_netzspeicher.py` (24; Schlüssel empfindlich und unempfindlich an den richtigen Stellen,
Ablegen und Laden, Aufräumen, ganzer Ablauf mit Ersatz-Nachweis). Gesamtreihe 4392 bestanden. Nebenbefund: Ein Test mit
Ersatz-Nachweis hatte in den **echten** Ordner des Nutzers geschrieben; `tests/conftest.py` gibt jetzt jedem Test einen
eigenen Zwischenspeicher.

**Nicht gemessen:** der Zeitgewinn am echten Teil (Schätzung rund 400 bis 500 s, nämlich der zweite Nachweis); er tritt erst
im **zweiten** Lauf ein. Das abgelegte Feld ist eine Verwirklichung des nicht deterministischen fTetWild-Netzes: Das
Original streut dadurch zwischen Läufen nicht mehr, die Zahlen des optimierten Teils ändern sich nicht.

### Stufe 4, gebaut: schneller Zusammenbau der Steifigkeit am Netz (15.11.2026)

**Gemessen vorher:** Zusammenbau 65 s von 519 s im Nachweis (13 %); in `form.assemble` an einem Quadernetz mit 141.120
Tetraedern (P2, 4 Punkte, 595.593 Freiheitsgrade) 58,6 s, davon **54,3 s die Elementmatrizen** (`coo_data`, 900
Auswertungen der Bilinearform, 6 Fäden) und 4 s die Umwandlung in die Matrix.

**Geändert:** `tetraeder_fe.steifigkeitsmatrix` rechnet je Block von `ZUSAMMENBAU_BLOCK = 20000` Tetraedern
`K_e = Summe_q w_q |J| B^T C B` mit Matrixprodukten. Der alte Weg bleibt als `steifigkeitsmatrix_skfem`
(Bezug für die Gleichheitsprüfung, Test auf die Fäden).

**Gemessen nachher:** 5,0 s gegen 58,6 s (Faktor 11,7), Arbeitsspeicher nach dem Zusammenbau 1,9 GB gegen 2,5 GB,
Unterschied der Matrix **relativ 3,3e-16**. Tests zuerst, `tests/test_zusammenbau_schnell.py` (13): gleich wie scikit-fem auf
geraden und verzerrten Tetraedern, P1 und P2, isotrop und orthotrop, unabhängig von der Blockgröße; symmetrisch;
Starrkörperbewegungen ohne Energie; gleiche Verschiebung im Gleichgewicht. Gesamtreihe 4405 bestanden.

**Nicht bitgleich:** Die Summation läuft anders, der Unterschied sind Rundungen. **Nicht an einem ganzen Lauf gemessen**;
erwartet etwa 60 s weniger je Nachweis (im ersten Lauf an einem Teil rund 120 s, danach 60 s).

### Stufe 4, ganzer Lauf gemessen; Vorlauf im Hintergrund verworfen (16.11.2026)

**Ganzer Lauf, `isotrop_kragarm`, 80 Iterationen, leerer Zwischenspeicher, Reihenfolge nacheinander:**

| | vor dem schnellen Zusammenbau (15.11.) | nach dem schnellen Zusammenbau |
|---|---|---|
| gesamt | 1047 s | **801 s** (-24 %) |
| Nachweis am optimierten Teil | 443 s | 364 s |
| Spannung am Original | 397 s | 254 s |

Die Auslastung am Netz lag in beiden Läufen bei 0,0048 (fTetWild nicht deterministisch, +19,3 gegen +19,7 %).

**Versuch: das Original während der Iterationen in einem eigenen Prozess vernetzen (`spawn`, Daemon, bei Speichertreffer
nicht gestartet).** Gemessen gegen denselben Lauf ohne Vorlauf: **1153 s gegen 801 s, also 44 % langsamer.** Die Iterationen
brauchten 2,2 statt 1,8 s je Iteration (192 gegen 153 s), der Nachweis 455 statt 364 s, und das Original im Hintergrund war
erst nach rund 1150 s fertig. Zwei gleichzeitige Rechnungen bremsen sich auf diesem Rechner stärker, als sie Zeit sparen
(passt zur früheren Messung, dass mehrere fTetWild-Läufe gleichzeitig langsamer sind). **Code und Tests wieder entfernt**, nichts
davon ist im Repository.

**Ebenfalls verworfen:** Knoten der Haut innerhalb von 0,02/0,05/0,1 mm zusammenfassen. fTetWild brauchte danach 561/587/644 s
(gleichzeitig gemessen, absolut zu hoch, der Trend zeigt aber nach oben), und die Haut war nicht mehr wasserdicht. Die
Kurzkanten sind nicht die Ursache der langen Vernetzungszeit.

**Offen:** Warum die Haut für fTetWild so teuer ist (Kugel mit 20.480 Dreiecken: 4,9 s, unsere Haut mit 26.274: 280 bis 367 s),
ist nicht geklärt. Die verlustfreien Hebel sind damit erschöpft; übrig bleiben `simplify` (-2 % Auslastung) oder ein anderer
Vernetzer.

### Nachweis schneller machen: Haut, Vorlauf, andere Vernetzer (16.11.2026)

**Ausgangslage:** fTetWild braucht für die Haut des Ergebnisses 280 bis 460 s, für eine Kugel mit 20.480 Dreiecken 4,9 s.

**Befund zur Ursache.** Die Haut **vor** dem Boolean mit dem CAD-Körper ist sauber (`ergebnis_optimiert.stl`: 0,3 % bzw. 2,7 %
Dreiecke mit Güte unter 0,1, fTetWild 52 s); **nach** dem Boolean sind es 16,8 % bzw. 21,5 % und Kanten bis 0,00002 mm. 74 bis 86 % der
Splitter liegen dicht an der CAD-Oberfläche und an den geschützten Zonen. Die Einrückung der Zonen (0,05 mm) ist nicht die Ursache
(mit 0,2 und 0,5 mm bleiben 19,7 und 18,5 % Splitter); ein feinerer Sehnenfehler macht es schlechter (26,9 % bei 0,002 mm).

**Haut vereinfachen (quadrisch, wie `postprocess/vereinfachen.py`), gemessen:**

| Teil | größte Abweichung | fTetWild | Nachweis gesamt | Auslastung (Bezug) |
|---|---|---|---|---|
| isotrop | 0,07 bis 0,08 mm | 106 bzw. 80 s | 178 bzw. 174 s gegen 393 s | 0,004807 / 0,004805 gegen 0,004812: **keine Verzerrung** |
| FDM | 0,012 mm | 181 s | 243 bis 247 s | 0,0366 / 0,03668 gegen etwa 0,0365: keine Verzerrung, aber kaum schneller als die bisherige Größenstufe |
| FDM | 0,037 mm | 137 s | 210 bis 230 s | 0,0359 / 0,0358: **-2 %** |
| FDM | 0,09 mm (Toleranz 0,1) | – | 176 bis 189 s | 0,0355 bis 0,0361: **-2 %** |

Die Verzerrung am FDM-Teil setzt zwischen 0,012 und 0,037 mm Abweichung ein; die Nachgiebigkeit ändert sich nicht. Der Nutzer will für den
FDM-Modus keine 2 %: **nicht eingebaut.** Ein Patch liegt nicht im Repository; der Code war `_putze_splitter` in `netz_vergroebern.py`
(Güte unter 0,1 als Splitter, Grenze 5 %, Reduktionen 0,7 bis 0,3, Prüfung auf dicht, Volumen, Abweichung). **Offen:** nur im
isotropen Modus einschalten (dort an einem Teil keine Verzerrung gemessen).

**Andere Vernetzer** (Wegwerf-Umgebung): TetGen 0.8.4 (AGPL) meldet an beiden Häuten Selbstdurchdringungen oder bricht in `insertpoint`
ab, auch nach Reparatur mit pymeshfix; an der gereinigten isotropen Haut schafft er 5,5 s, an einer anderen 84 s mit Tetraedern bis
5e-12 mm^3 Volumen. Netgen 6.2.2608 (LGPL): „STL Triangle degenerated“, „TRIG has 2 neighbours“, 0 Tetraeder. Gmsh: früher gemessen,
entartete Tetraeder. CGAL `Mesh_3` (GPL): nicht getestet, kein Windows-Rad geprüft. Knoten der Haut zusammenfassen (0,02 bis 0,1 mm):
Haut nicht mehr dicht, fTetWild 561 bis 644 s. **Kein Ersatz für fTetWild gefunden.**

**Gleichzeitig vernetzen, dreimal gemessen, verworfen:**
- Zwei fTetWild-Läufe allein auf dem Rechner: nacheinander 758 s, gleichzeitig 426 s Wanduhr.
- Ganzer Lauf, Original im Hintergrund **ab Beginn der Iterationen**: 1153 s gegen 801 s (die Optimierung braucht alle Kerne).
- Ganzer Lauf, **ganze Rechnung** des Originals ab Beginn des Nachweises im Hintergrund: 1278 s.
- Ganzer Lauf, nur das **Vernetzen** des Originals im Hintergrund: 1300 s (der Hintergrundprozess war erst nach rund 920 s fertig,
  allein braucht er 55 bis 69 s; im Nachweis am Hauptprozess 534 s gegen 393 s).
Das **Original ist keine teure Haut:** Vernetzen 55 bis 70 s, der Rest von rund 200 s ist die Rechnung. Gleichzeitiges Arbeiten bringt hier
nichts. Code, Tests und die Aufteilung `vernetze_fuer_nachweis` sind wieder entfernt.

**Ganzer Lauf mit schnellem Zusammenbau:** 801 s statt 1047 s (siehe oben); mit leerem Zwischenspeicher am isotropen Beispiel.

## Splitter an der Naht: Umdrehen, verlustfreies Zusammenziehen, kleine Hülle (16.11.2026)

Ziel war, die Splitter der Haut nach dem CAD-Boolean ohne Verzerrung zu beseitigen. Alles am FDM-Beispiel (`test1_kragarm`), Haut vor dem
Vergröbern 23 850 Dreiecke mit 5 126 Splittern (21,5 %). **Art der Splitter (gemessen):** 4 674 Nadeln (kürzeste Kante unter 0,2 x längste,
mittlere Länge 5 mm, Höhe 0,03 mm, kürzeste Kante 0,1 mm) und 452 Kappen. Es sind Fächer an dichten Punktreihen der Schnittkante.

| Versuch | Splitter danach | Abweichung | Urteil |
|---|---|---|---|
| Diagonalen auf ebenen Flächen umdrehen (Winkel 0,1 bis 5 Grad) | 4 565 bis 4 373 | 0,001 bis 0,049 mm | hilft kaum |
| VTK `vtkDecimatePro`, Fehler 0,001 bis 0,02 mm | 416 bis 1 250 | 0,35 bis 1,4 mm | Fehlergrenze wirkt nicht, unbrauchbar |
| `fast-simplification` verlustfrei (MIT, nur Testumgebung) | 4 748 | 0,00001 mm | nur 4 % weniger Dreiecke |
| fTetWild `simplify=True`, Hülle 1e-4 / 2e-4 / 4e-4 (gleichzeitig) | | | Auslastung 0,03568 / 0,03603 / 0,03603 (Basis 0,0360), aber 250 762 / 180 914 / 146 758 Tetraeder |
| fTetWild `simplify=True`, Hülle 4e-4 einzeln, zweimal | | | 243 und 255 s, Auslastung 0,03599 und 0,03675 |
| fTetWild `simplify=True`, Hülle 7e-4 einzeln, zweimal | | | 178 und 181 s, Auslastung 0,03577 und 0,03681 |

Basis ohne `simplify` (einzeln, drei Läufe): 176 bis 189 s, Auslastung 0,0355 bis 0,0364. Die Hüllenwerte ändern die Auslastung nicht über
das Rauschen (rund 0,9 %) hinaus, **sparen aber im ganzen Nachweis keine Zeit:** bei 7e-4 gleich, bei kleinerer Hülle langsamer, weil mehr
Tetraeder entstehen. Die frühere Messung (`simplify` mit 1e-3: fTetWild allein 165 s gegen 454 s) galt dem isotropen Teil und der Zeit des
Vernetzens allein; im ganzen Nachweis am FDM-Teil kommt davon nichts an. Die fTetWild-Parameter (Optimierungsschritte, Abbruchenergie, Hülle
5e-3, `coarsen`) waren schon vorher gemessen und bringen keine Zeit.

**Folgerung:** Ohne Verzerrung ist die Haut nicht billiger zu bekommen. Offen bleibt nur die Reparatur der Naht selbst (Schnittkante neu
vernetzen mit festen Randpunkten, oder der Boolean im Dichtefeld), beides größere Umbauten. Nichts davon ist im Programm.

## Schalter „Spannung am Original“ und Menütext „Anisotrop (FDM-3D-Druck)“ (16.11.2026)

- **Schalter** (`original_spannung` in `Optimierungsvorgaben`, `kein_original` in `rechne_projekt`, `--kein-original`, Feld „Spannung am Original
  rechnen“ im Fenster). Er gilt in beiden Modi, ist voreingestellt an und steht ohne den Nachweis am Netz still. Aus: Das Original wird weder
  gerechnet noch aus dem Zwischenspeicher gelesen, die Ausgabe hat nur das optimierte Netzfeld, keine Warnung; die Ansicht zeigt dort die
  Voxelwerte. Alte Dateien ohne die Angabe gelten als „an“. **Keine Zahl des Nachweises ändert sich.**
- **Gemessener Nutzen** (isotropes Beispiel, leerer Zwischenspeicher): Vernetzen 55 bis 70 s plus Rechnung rund 200 s, zusammen etwa 255 bis
  270 s von 801 s. **Am FDM-Teil nicht getrennt gemessen**, dort geschätzt 150 bis 200 s (Annahme).
- **Menü:** „FDM-Druck“ heißt „Anisotrop (FDM-3D-Druck)“ (englisch „Anisotropic (FDM 3D printing)“); die Kennung `fdm` bleibt.
- Tests: `python -m pytest` 4426 bestanden, 1 übersprungen; `ruff check` und `ruff format --check` sauber.

## Knopf „Spannung am Original jetzt rechnen“ (16.11.2026)

- **Was:** `projekt.rechne_original_spannung` rechnet das Original (voller Bauraum) am Netz ohne Lauf, vor oder nach der Optimierung; Zwischenspeicher
  zuerst, Fehler als Satz mit Grund. `projekt.original_schluessel` ersetzt die doppelte Schlüsselbildung in `_schreibe_netzspannung`.
  Im Fenster: Knopf unter dem Schalter „Spannung am Original rechnen“, Rückfrage vorher, Rechnung im Faden (`OriginalWerk`), Knöpfe währenddessen
  gesperrt. Bei einem Treffer im Zwischenspeicher keine Rückfrage.
- **Regel (Nutzer, 16.11.2026):** Die Ansicht „Spannung Original“ steht nur zur Wahl, wenn das Original am Netz gerechnet ist (Lauf, Zwischenspeicher oder
  Knopf). Die frühere Voxelansicht des Originals entfällt damit. Ändern sich Bauteil, Lager, Lasten oder Werkstoff, gilt das Feld nicht mehr
  (Schlüssel passt nicht).
- **Ablage:** Zwischenspeicher, **nicht** die Projektdatei. Das Feld überlebt nur, solange der Speicher den Eintrag behält. Annahme, vorgemerkt: Soll es dauerhaft im
  Projekt stehen, ist das ein eigener Umbau (Packen und Läufe in `config/projektdatei.py`).
- **Tests:** `python -m pytest` 4444 bestanden, 1 übersprungen; `ruff check` und `ruff format --check` sauber. Neu: `test_original_spannung.py`,
  `test_ui_original_spannung.py`; zwei Tests in `test_ui_spannung.py` auf die neue Regel gestellt.
- **Zeitleiste ohne Original** (isotrop, aus `vl_nein.json`, gemessen): Aufbau 1,8 s, Optimierung 154 s, Nachbearbeitung 7 s, Festigkeitsprüfung 10 s,
  volles Teil 9 s, Nachweis am Netz 364 s, Schreiben etwa 2 s, zusammen etwa 550 s; das Original kostet 253 s dazu (801 s). FDM: letzte volle
  Zeitleiste von vor dem schnellen Zusammenbau (1054 s); **nach dem Zusammenbau nicht neu gemessen**, Schätzung ohne Original 7 bis 9 Minuten.
- **CalculiX:** bleibt Entwicklungswerkzeug (GPL-2.0-oder-später, nicht ausgeliefert). Nicht in die Optimierungsschleife (Dateiweg, Prozessstart je
  Rechnung, keine Sensitivitäten) und nicht als Nachweis-Löser (das Vernetzen ist der Hauptposten, nicht die FE). Mögliche optionale Gegenprobe mit
  vom Nutzer installiertem `ccx`; Entscheidung nach der Abnahme (Roadmap 2).

## Kraft am Lagerrand und alle Kombinationen aus Kraft, Lager und Offset (16.11.2026)

- **Anlass (Nutzer):** Im Projekt `Wandwinkel.sopt` brach der Aufbau mit „Lastfall 1 greift an gesperrten Freiheitsgraden an“ ab. Ursache gemessen: Die
  Randknoten einer Bohrung gehören zur Kraftfläche und zum Lager. Es trat auch mit sauberen Zylinder-Lagern an den Bohrungen auf (nachgestellt).
- **Änderung** (`geometry_in/aufbau.py`, `_ohne_lagerlast`; Konzept, Abschnitt Lager und Federlager): Knoten der Kraftfläche, die das Lager sperrt, tragen nichts; je
  Komponente übernehmen die übrigen Knoten den Rest (Faktor Soll/Rest), die Gesamtkraft bleibt wie angegeben. Gesperrt wird je Freiheitsgrad. Warnung mit Anteil der
  Knoten. Liegt eine Komponente mit Last ganz am Lager, bleibt es ein Fehler („ganz am Lager“). Die Prüfung in `core/problem.py` bleibt als letzte Sicherung.
  Am Wandwinkel: 366 von 31 703 Angriffsknoten (1,2 %).
- **Befund, nicht behoben:** Die Lager `lager5` und `lager6` im Wandwinkel sind **Ebenen-Auswahlen** (13 909 und 27 354 Knoten): Eine Ebene nimmt alle materiellen
  Knoten innerhalb einer Voxelkante um die unendliche Ebene, also Scheiben quer durch das Teil. Sie entstehen, wenn man im Fenster eine gekrümmte Fläche anklickt. Für
  Bohrungen ist „Zylinder“ richtig. Das ist Gegenstand von Roadmap-Punkt 7 (Auswahl: angeklickte Fläche statt Ebene, Strg+Klick, Zuweisung an alle).
- **Alle Kombinationen** (`tests/test_auswahl_kombinationen.py`, 11 Fälle am Dreieck-Prisma: Kraft und Lager auf benachbarten Flächen, Offset mit Lager, Offset mit
  Kraft, Offset an beiden, Kraft und Lager auf mehreren Flächen, zwei Kräfte oder Lager nebeneinander, überlappende Offsets): alle bauen auf, Gesamtkraft stimmt, an
  gesperrten Freiheitsgraden steht keine Kraft. **Nur auf Konfigurationsebene geprüft, nicht im Fenster.** Ob diese Fälle vor der Änderung scheiterten, wurde nicht einzeln
  gemessen (der Kantenfall tut es nach dem Mechanismus).
- Ein Test (`test_lastarten_gesamt`, Last und Lager auf derselben Wand) erwartet nun „ganz am Lager“ statt „gesperrten Freiheitsgraden“; die Absicht (Abweisen) ist gleich.
- Tests: Suite 4451 bestanden, 1 angepasst; die betroffenen Dateien danach grün. `ruff check` und `ruff format --check` sauber.

## Auswahl mit Strg, Offset-Seite, Maus (16.11.2026)

- **„Mehrfach“ entfällt** (Nutzer). Statt dessen in den Modi Lager, Kraft und Geschützt: **Strg+Klick sammelt** Flächen oder Bohrungen (eingefärbt in der Farbe der Art),
  **Strg loslassen**, ein Klick ohne Strg, der Knopf noch einmal oder ein Moduswechsel **legt die Definition auf alle zugleich an** (`Hauptfenster._lege_an`,
  `eventFilter`). Kraft: Gesamtkraft verteilt sich auf alle Stellen (bestehende Mehrfachkraft); Lager: eine Auswahlliste; Geschützt: je Fläche eine Zone (`name_1`, `name_2`);
  Offset bei Kraft und Lager: Zonen `name_zone1` ... Druck, Moment und Federlager bleiben erreichbar als **Art** im Dialog von Kraft und Lager (vorher nur über „Mehrfach“).
- **Offset auf einer ebenen Fläche:** Haken „symmetrisch (beide Seiten)“, voreingestellt an; sonst eine Richtung, ein Knopf kehrt sie um (`MarkierDialog.seite`).
- **Maus** (Nutzer): rechte Taste = verschieben, Mausrad drücken = drehen, Doppelklick Rad = einpassen, Rad scrollen = zoomen, links nur markieren. Voreinstellung und die
  gespeicherten Einstellungen des Nutzers (Registry `maus/…`) umgestellt. Strg und Umschalt ändern die Belegung nicht, damit man beim Sammeln drehen kann. Beim Loslassen von Strg
  mitten in einer Kamerabewegung wartet das Definitionsfenster auf deren Ende.
- **Nicht gemessen:** Alles Fensterverhalten ist mit simulierten Klicks und Tasten (offscreen) geprüft, nicht mit Maus und Tastatur; Strg+Klick und Strg-Loslassen sind am echten Gerät noch zu bestätigen.
- **Offen** (Roadmap 7): (2) Klick wählt die angeklickte, zusammenhängende Fläche statt der unendlichen Ebene
  (neue Auswahlart `flaeche`, Konzeptänderung nach Freigabe -- vom Nutzer noch nicht beantwortet).
- Tests: 4481 bestanden, 1 übersprungen; `ruff check` und `ruff format --check` sauber.

## Klick auf Vorhandenes bearbeitet (17.11.2026)

Nutzerwunsch vom 16.11.2026, gebaut aus der Ferne (der Nutzer war nicht am PC; nur offscreen geprüft).

- **Ablauf:** Ist kein Markiermodus an, sucht ein Klick im Bild Lager, Federlager, Kräfte und geschützte Bereiche, die der Punkt trifft
  (`ui/bearbeiten.py: finde_unter_klick`, qt-frei). Ein Treffer öffnet **denselben `MarkierDialog`** wie beim Anlegen, vorbelegt (`Vorbelegung`: Betrag, Richtung, Offset, Seite);
  mehrere Treffer fragen zuerst, welcher gemeint ist. Federlager, Druck, Moment und Torsion öffnen statt dessen die Liste (das Fenster kennt deren Angaben nicht).
- **Offset und Seite werden zurückgelesen** (`zonenmass`): gespeichert ist nur der Quader bzw. Hohlzylinder; symmetrisch = Mitte auf der Fläche (Dicke = 2 x Offset),
  einseitig = Mitte eine halbe Dicke daneben (`ins Bauteil` oder `nach außen`). **Das ist eine Annahme aus der Geometrie**, getestet an Quadern, die `zone_aus_ebene` baut, nicht an Dateien von Hand.
- **Zonen gehören zum Lager über den Namen** (`name_zone`, `name_zone1`, ...). Umbenennen nimmt sie mit. Wer den Namen einer Zone von Hand ändert, löst die Zuordnung.
- **Zone nur neu gebaut, wenn Offset oder Seite sich ändern**; sonst bleibt sie genau, wie sie war. Offset 0 nimmt sie weg, ein Offset bei einem Lager ohne Zone legt sie an.
  Bei **mehreren Zonen** (mehrere Stellen) ist der Offset im Fenster gesperrt (sonst müsste jede Stelle einzeln neu geklickt werden): dort ändert die Liste ihn.
- Änderungen laufen über `ui/lasten.py` (`zeilen_aus`/`uebernimm`): Lastfall, Verteilung und gesperrte Richtungen bleiben, die Prüfung (doppelte Namen usw.) gilt auch hier.
  `_baue_zone` ist jetzt die **eine** Stelle, an der aus Fund, Offset und Seite eine Zone wird (vorher inline in `_lege_an`).
- **Grenze:** Die Suche nutzt dieselbe Auswahl wie die Rechnung: Eine Ebene reicht unendlich weit (siehe Punkt 2 oben); ein Klick auf einer gekrümmten Fläche kann daher mehrere Ebenen-Lager treffen.
- **Nicht gemessen:** Klickverhalten mit echter Maus; Treffsicherheit an gekrümmten oder schrägen Flächen.
- Tests: `test_bearbeiten_unter_klick.py` (18), `test_ui_bearbeiten.py` (29).

## Optimierungsdurchsicht und erste Umsetzung (17.11.2026)

Auftrag des Nutzers: den Code Stück für Stück auf Optimierungen durchsehen (Opus, hoch; nur lesen und messen), danach F1, F4, F6, F7 umsetzen. Der Bericht des Agenten liegt nicht im Repository
(Arbeitsordner der Sitzung); hier steht, was daraus **gemessen** ist und was umgesetzt wurde.

**Wo die Zeit liegt** (`test1_kragarm`, 2 mm, 150 Iterationen, ohne Nachweis, Wanduhr): ganzer Lauf 355 s; Optimierung 87 %; darin Mehrgitter-Aufbau 100 s (Galerkin 54 s, Lanczos 25 s), Lösen 140 s, Festigkeit 58 s,
Kette 42 s, MMA 10 s. Bei 1 mm ist der Überhang-/Brückenfilter mit 35 bis 40 % je Iteration der größte Block (am 14./15.11. schon beschleunigt; kein neuer Kandidat gemessen).
**Messmethode:** `cProfile` ordnet Aufrufe der CAD-Bibliothek (OCP) falsch zu (261 s Profil bei 102 s Wanduhr); die früheren Zahlen „23 s STEP-Körper" und „Ausreißer 520 s `lies_step_koerper`"
sind sehr wahrscheinlich dieselbe Fehlzuordnung (mit Wanduhr: STEP und exakte Zonen 0,13 s). Für Zeitmessungen mit OCP gilt: Wanduhr, nicht `cProfile`.

**Umgesetzt (Tests zuerst: `test_mehrgitter_fest.py`, `test_zusammenbau_int32.py`):**
- **F1** (`fem/mehrgitter.py`): Stapelprodukt statt `einsum` ohne `optimize` für die Elemente am Lager; die gemaskten Prolongationen und ihre Transponierten liegen **in der Struktur** (einmal je Aufgabe,
  `MehrgitterStruktur.prolongationen/restriktionen`, von Hand gebaute Strukturen rechnen sie weiter selbst).
- **F4:** Lanczos läuft auf der parallelen Matrix (nur die Hülle für diesen Aufruf; `Hierarchie.matrizen` bleibt scipy). Bitgleich.
- **F6:** Die Diagonale der feinsten Matrix kommt aus festen Plätzen (`MehrgitterStruktur.diagonalplaetze`, vom Operator einmal blockweise gesucht), **nach einer Prüfung** (Platz liegt in seiner Zeile und zeigt auf die Diagonalspalte),
  sonst wie früher `k.diagonal()`. Bitgleich.
- **F7** (`fem/zusammenbau.py`): `datamap` und `indices` in int32, solange die Zahl der Nichtnullen hineinpasst (`indexdtyp`, Grenze 2.147.483.647; bei test1 etwa ab 0,45 mm), sonst int64. `indptr` bleibt int64.

**Vorher-Nachher** (`bench_vorher_nachher.py`, gleiche Eingabe, Median aus 3 bis 5, nacheinander; alter Stand = HEAD in einem eigenen Arbeitsordner):

| | 2 mm vorher | 2 mm nachher | 1 mm vorher | 1 mm nachher |
|---|---:|---:|---:|---:|
| Galerkin je Aufruf | 340 ms | 80 ms | 1.441 ms | 566 ms |
| Löser-Aufbau (`MehrgitterLoeser`) | 576 ms | 257 ms | 2.714 ms | 1.303 ms |
| Zusammenbau der Matrix | 126 ms | 130 ms | 844 ms | 893 ms |
| Nichtnullmuster (datamap + indices) | 310 MB | 155 MB | 2.096 MB | 1.048 MB |
| Speicherzuwachs beim Zusammenbau | 345 MB | 310 MB | 2.411 MB | 2.096 MB |
| Arbeitsmenge des Prozesses nach dem Aufbau | 885 MB | 697 MB | 3.882 MB | 2.636 MB |

Ergebnis gleich: dieselben 18 CG-Schritte, Norm der Lösung bis auf die letzte angezeigte Stelle gleich, Summe der Lösung um höchstens 1e-15 relativ verschieden (Rundung; F1 ist nicht bitgleich).
**Der Zusammenbau wurde um etwa 4 bis 6 % langsamer** (int32-Plätze, die `np.add.at` intern umwandelt); das ist bei 1 mm 0,05 s je Iteration gegen 1,4 s Ersparnis im Löser-Aufbau. Ein ganzer 150-Iterationen-Lauf
nach der Änderung ist **nicht** gemessen; der Agent maß F1+F4+F5 zusammen im ganzen Lauf mit −14 % der Schleife (302,6 -> 259,2 s). Hier fehlt F5, dafür kommen F6 und F7 dazu.

**Offen aus der Durchsicht (nicht umgesetzt):** F2 (neun FE-Operatoren nach der Schleife bauen dasselbe Muster neu: 2 mm −12 s, bei 1 mm geschätzt −85 s, bitgleich; das Muster muss übergeben statt global gemerkt werden),
F3 (Dichtefilter per `fftconvolve`: 1 mm 4 bis 6 %, nicht bitgleich, im ganzen Lauf nicht gemessen), F5 (b1n faltet dasselbe x dreimal, unter 1,5 %). Nicht geprüft: Nachweis am Netz, ganzer 1-mm-Lauf, UI im Fenster, andere Bauteile
(Zahl der Lagerelemente bei F1 und Filterradius bei F3 hängen am Bauteil).

### Nachtrag 17.11.2026: ganzer Lauf nach F1/F4/F6/F7 und F2 umgesetzt

**Ganzer Lauf** (`test1_kragarm`, 2 mm, 150 Iterationen, `--kein-nachweis --keine-nachrechnung`, Wanduhr, nacheinander, nichts parallel):

| | Bezug | nach F1/F4/F6/F7 | zusätzlich F2 |
|---|---:|---:|---:|
| ganzer Lauf | 355,3 s | 307,9 s | **294,6 s** |
| Schleife (150 Iterationen) | 302,6 s | 257,1 s | 257,6 s |
| `faktorisieren` (Mehrgitter-Aufbau) | 100,4 s | 50,1 s | 46,6 s |
| Galerkin / Lanczos | 53,7 / 24,8 s | 12,7 / 17,3 s | |
| nach der Schleife: `nachgiebigkeit_voll` | 2,8 s | 2,6 s | 1,1 s |
| `spannungsbild` | 6,2 s | 5,8 s | 2,8 s |
| `pruefe_festigkeit` | 10,1 s | 9,6 s | 5,1 s |
| `auslastung_voll` | 8,4 s | 7,9 s | 3,4 s |

Gesamt **−17 %** gegenüber dem Bezug. **Ergebnis:** F1/F4/F6/F7: Nachgiebigkeit je Iteration höchstens 3e-13 relativ verschieden (Rundung in F1), Dichtefeld höchstens 1e-10, binarisiert identisch, Urteil gleich.
F2 gegen den Lauf davor: Nachgiebigkeit, Dichtefeld und `spannungsbild.npz` **bitgleich** (Abweichung 0; Dateivergleich Byte für Byte).

**F2 (umgesetzt):** `FEOperator.mit_werkstoff` baut den Nachbarn mit anderem Werkstoff aus dem Festen des ersten (Muster, Zuordnung, Gitter von pyMOTO, Mehrgitter-Struktur mit Prolongationen);
`Zusammenbauer.mit_elementmatrix` teilt das Muster. `erzeuge_operator(..., vorlage)` ist die eine Stelle: Eine Vorlage, die nicht zu Gitter, Lagern und Federn passt (`FEOperator.passt_zu`), wird nicht benutzt.
`pruefe_festigkeit`, `spannungsbild`, `nachgiebigkeit_/auslastung_vollstaendig_gefuellt` nehmen `vorlage=` (Vorgabe `None` = wie früher); `projekt.py` gibt den Operator der Optimierung mit. **Kein globaler Zustand** (CLAUDE.md).
Tests: `test_operator_teilen.py` (23). Noch offen aus F2: Der volle Entwurfsraum wird dreimal mit derselben Matrix gelöst (geschätzt 2 bis 3 s bei 2 mm, nicht gemessen).
**Nicht gemessen:** Lauf mit Nachweis am Netz, 1 mm (F2 bei 1 mm bleibt eine Hochrechnung: neun Operatoren à 7,5 s), andere Bauteile.


### Nachtrag 17.11.2026: ganzer 1-mm-Lauf gemessen

`test1_1mm` (318.087 Elemente, 1 mm, 150 Iterationen, `--kein-nachweis --kein-original --keine-nachrechnung`, Wanduhr, nichts parallel; **Stand nach F1/F4/F6/F7 und F2, kein Vergleichslauf davor**): ganzer Lauf **2.624 s (43,7 min)**, Optimierung 2.614 s, die vier Rechnungen nach der Schleife nur `nachgiebigkeit_voll` 6,0 s, Netz 0,8 s.
Je Iteration 17,4 s: `zustand` 5,3 s (Aufbau/Faktor 1,3 s, Zusammenbau 0,9 s, Lösen), Kette vorwärts 1,5 s + rückwärts 3,9 s (zusammen 31 % der Schleife; Überhang-/Brückenfilter bleibt der größte Block), MMA 2,1 s, Festigkeit 2,3 s. Galerkin 0,56 s und lambda_max 0,2 s je Aufruf sind nicht mehr dominant.
**Nicht gemessen/offen:** Vergleich mit dem Stand vor F1 bei 1 mm (nur Teilmessungen); Exit 1 am Ende: `Schwellenkorrektur gescheitert ... Netz nach dem Abschneiden an der Bettebene nicht geschlossen` (nicht untersucht, ob schon vorher so).

### Nachtrag 17.11.2026: Netzfehler am 1-mm-Lauf behoben

Ursache des Exit 1 am Ende des 1-mm-Laufs (derselbe Fehler wie im 56-Minuten-Lauf vom 09.11.2026): Bei Schwelle 0,5 liegen 724 Knoten bei z ≈ 1e-8 praktisch auf der Bettebene, der Schnitt dort bleibt offen (34 offene Kanten, `fill_holes` heilt nicht); bei 0,45/0,4/0,3 geschlossen. Die Bisektion scheiterte am ersten solchen Schwellenwert, der Rückfall auf 0,5 danach ebenfalls.
Korrektur in `_unten_abschneiden`: zweiter Schnitt `BETT_VERSATZ_MM` = 1e-3 mm tiefer, Knoten darunter auf die Ebene (nur wenn der erste offen bleibt; im Konzept eingetragen). Am gespeicherten Feld: 0,5 jetzt geschlossen (114.460 mm³), die übrigen Schwellen unverändert. Test nachgestellt (`test_knoten_auf_der_schnittebene_...`), Suite 4581 grün, Ruff sauber.
**Nicht gemessen:** der Fertigstellungsschritt des ganzen Laufs mit Boolean am 1-mm-Feld (nur `zu_netz`), andere Bauteile.

### Nachtrag 17.11.2026: Überhang-/Brückenfilter rückwärts auf Threads

Neu gemessen (1 mm, 318.087 Elemente, 3 Adjungierte, nur `backward_many` des Filters; Median aus 3): 3,6 s je Aufruf, verteilt auf viele kleine NumPy-Arbeiten (`_hoch_mehrere` 0,8, `_brueckenkandidat` 0,8, eigene Zeit 0,6, `_brueckenvorrat` 0,6, `_normierung` 0,4 s) -- kein einzelner Block mehr; er wurde am 13. bis 15.11. schon dreimal beschleunigt.
**Umgesetzt:** `_bruecken_rueckwaerts` ist geteilt: `_brueckengewichte` (Kandidaten, Normierung, Gewichte je Verschiebung; hängt **nicht** an den Adjungierten) und das Anwenden von oben nach unten. `backward_many` rechnet die Gewichte ab `THREAD_SCHWELLE` (100.000 Elemente, wie `fem/parallel.py`) auf `THREADS` (4) Threads vorweg, höchstens `2 * THREADS` Schichten voraus (Speicher).
**Ergebnis:** 1 mm 3,65 -> 3,02 s (-17 %), **bitgleich** (16 Fälle in `test_ueberhang_schichten_parallel.py`). Mehr Threads sind langsamer (3: 2,89 s, 6: 3,42 s, 8: 3,69 s, 12: 4,00 s): die Rechnung ist durch den Speicher begrenzt. Bei 2 mm ist Parallel langsamer (0,13 -> 0,22 s), deshalb seriell unter der Schwelle.
Je Iteration etwa 0,6 s von 17,4 s (rund 4 %); **ein ganzer 1-mm-Lauf danach ist nicht gemessen.** Der Vorwärtsweg lässt sich nicht so teilen (jede Schicht hängt an der darunter).
Die eingefrorene Referenz in `test_bruecke_rueckwaerts_bitgleich.py` nimmt den neuen Parameter `gewichte` an und ignoriert ihn.

### Nachtrag 17.11.2026: F3, Dichtefilter per FFT

`Dichtefilter._falte` nimmt `scipy.signal.fftconvolve(..., mode="same")` statt `ndimage.convolve`. **Gemessen** (synthetisch, 216 bis 318.087 Elemente, Kerne 1x3x3 bis 21x21x21; `bench_falte_grenzen.py` im Arbeitsordner): ab etwa 75 Abgriffen (3x5x5) ist die FFT schneller, bei den Kernen der Läufe (179 bis 703 Abgriffe) 5- bis 11-mal; darunter ist die direkte Faltung schneller, aber nur um wenige Millisekunden (3x3x3 auf 318.087 Elementen 5,8 gegen 12,6 ms). **Deshalb keine Umschaltschwelle** und keine neue Konstante.
Die Stufe in der Kette: 2 mm vorwärts 6,8 -> 2,2 ms, rückwärts (3 Ableitungen) 20,5 -> 6,7 ms; 1 mm vorwärts 181 -> 24 ms, rückwärts 546 -> 80 ms.
**Nicht bitgleich** (Summationsreihenfolge), Abweichung der Faltung höchstens 1e-14 relativ. Ganzer 2-mm-Lauf (150 Iterationen) gegen den Lauf davor: Nachgiebigkeit je Iteration höchstens 3e-13 relativ verschieden (erste Abweichung über 1e-12 in Iteration 50, danach nie über 1e-9), Dichtefeld höchstens 3e-11, **binarisiert identisch (0 von 46.800)**, Urteil „beanstandet" wie vorher. Der Lauf ist beim Dichtefeld also nicht mehr bitgleich zu `lauf_150_f2`, aber gleich im Ergebnis.
**Die Zeit des ganzen Laufs ist nicht belegt:** er lief 20 % langsamer (310,7 gegen 257,6 s in der Schleife), aber auch alle Teile, die F3 gar nicht berührt (Löser 143 -> 179 s, MMA 10 -> 14 s); der Rechner war offenbar anders belastet. Der Gewinn von F3 liegt bei 2 mm bei rund 2 s je Lauf und geht in dieser Streuung unter; bei 1 mm erwarte ich etwa 0,5 s je Iteration (aus den Stufenzahlen oben, im ganzen Lauf nicht gemessen).
**Neue Tests:** `test_dichtefilter_fft.py` (Faltung, Vorwärts- und Rückwärtsweg gegen die direkte Faltung auf 1e-12, Nenner der aktiven Elemente positiv).

### Nachtrag 17.11.2026: Abbruch bei der Umschaltung auf b1n (Kopfhalter) und Zusammenhangsprüfung

**Befund** (Kopfhalter, `zwischenspeicher.sopt`, 1,75 mm, 71 x 130 x 65 = 599.950 Elemente, Mindestdicke 5,25 mm aufgelöst gegen 1,8 mm verlangt): Der Lauf brach nach rund 40 Minuten in Iteration 50 ab, genau bei der Umschaltung auf b1n: „Der AMG-Löser ist nach 51 Iterationen nicht mehr vorangekommen ... Residuum 6,486e+02". Aus dem Checkpoint (Iteration 50) **nachgestellt** (gleiche Zahlen). Der Aufrufstapel zeigt: Das Mehrgitter scheiterte zuerst, der AMG ist nur der Rückfall.
**Ursache (gemessen am erodierten Entwurf, eta 0,75, Checkpoint):** Bei Dichte 0,5 hing ein Lastgebiet (1.159 Elemente, 595 belastete Knoten-Elemente) an keinem Lager; es verband sich erst bei Dichte 0,2 bis 0,25 mit dem Hauptteil. Bei 0,01 blieben 115 Elemente ohne Lager. Das System ist praktisch singulär. Warum die Löser bei einer Verbindung mit Dichte 0,2 (Steifigkeit 0,008) schon scheitern, ist **nicht untersucht**; die Schwelle 0,5 ist gewählt, weil sie der Binarisierung folgt, nicht aus einer Messung der Löser.
**Behoben:** `lastweg_unterbrochen` (`optimize/robust.py`) und die Prüfung in `RobusteFormulierung.pruefe_umschaltung(iteration, x)`: Die Umschaltung wartet, bis jeder belastete Knoten über Flächennachbarn mit Dichte über `umschalt_zusammenhang` (0,5) an ein Lager anschließt (Federlager zählen: `FEOperator.stuetz_dofs`). Neuer Zähler `Umschaltzustand.verschoben` (Checkpoint, Meldung; ältere Checkpoints ohne das Feld bleiben lesbar). Konzept und Bericht nennen die Konstante.
**Geprüft:** `test_umschaltung_zusammenhang.py` (24 Tests: Funktion, Umschaltung, Zustand, Meldung). Am echten Checkpoint: Iteration 50, 51, 52 laufen durch (c = 21.100, 14.053, 12.500), `phase` bleibt `v0`, also wurde verschoben (zweimal bestätigt, mit und ohne Festigkeitsbedingung). Ganze Suite 4629 bestanden (ein Test, der die Berichtsanmerkungen prüfte, kannte die neue Konstante nicht und wurde ergänzt), Ruff sauber.
**Folgen und Annahmen:** (1) Die Prüfung kostet bei Grauanteil <= 0,3 eine Ketten-Vorwärtsrechnung je Iteration, solange sie wartet (der Überhangfilter merkt sich nur einen Lauf). Nicht gemessen. (2) Bleibt der Zusammenhang aus, gilt für den Lauf keine Mindestdicke nach b1n; die Meldung sagt es. Ob der Entwurf ihn später von selbst erreicht, ist offen. (3) Reißt der Lastweg **nach** der Umschaltung, bricht der Lauf wie vorher ab; nur die Fehlermeldung nennt dann die Ursache nicht. (4) Die Schwelle ist an einem Bauteil gemessen [A]. Die Tests mit der winzigen Platte (`test_mindestgroesse_b1n.py`) laufen mit Schwelle 0,01, weil dort der erodierte Entwurf die belastete Kante wegfrisst.

### Nachtrag 17.11.2026: Gitterfolge 2 mm -> 1 mm, zweiter Versuch (Spike, nichts eingebaut)

**Ablauf** (`spike_gitterfolge.py` im Arbeitsordner, keine Änderung am Programm): 2-mm-Lauf von `test1_kragarm` (150 Iterationen, Entwurfsvariablen x aus dem Checkpoint) trilinear auf das 1-mm-Gitter (153 x 77 x 27) übertragen, Fortsetzung ab Iteration 100 (p = 3, beta = 16, b1n bereits umgeschaltet, V*_dil neu gesetzt, ohne Optimiererzustand), 40 Iterationen, `--kein-nachweis --keine-nachrechnung`.
**Ergebnis gegen den vollen 1-mm-Lauf (150 Iterationen):**

| | voll 1 mm | Gitterfolge |
|---|---:|---:|
| Zeit der feinen Stufe | 2.577 s | 710 s (40 Iterationen) |
| dazu der 2-mm-Lauf | -- | rund 300 s |
| c in der letzten Iteration (b1n) | 8,449 | 8,484 (+0,4 %) |
| Nachgiebigkeit des gedruckten Entwurfs | 6,927 N*mm | **7,155 N*mm (+3,3 %)** |
| Masse | +0,10 % | +0,24 % gegen das Ziel |
| Festigkeitsbedingung | 0,061 | 0,066 |
| binarisierte Elemente verschieden | -- | 27.678 von 318.087, **IoU 0,78** |

**Lesart:** rund 2,6-mal schneller (rund 1.010 gegen 2.577 s), die Zielfunktion der Schleife fast gleich, aber der gedruckte Entwurf 3,3 % weicher und die Topologie deutlich anders. Das ist dieselbe Abweichung (3,30 %) wie beim ersten Versuch vom 27.10.2026, der das Kriterium „höchstens 2 %" verfehlte. **Nicht geprüft:** Ort der höchsten Auslastung, gekippte Zellen, andere Bauteile, andere Startiteration (nur 100), mehr Iterationen in der feinen Stufe (c fiel bei Iteration 139 noch). Nichts davon ist eingebaut; die Entscheidung liegt beim Nutzer.

### Nachtrag 17.11.2026: Messreihe zur Beschleunigung (Sprache, Speicher, Numba, float32, Abbruch)

Anlass: Der Nutzer fragte, ob eine andere Sprache oder Bibliothek das Programm schneller macht. Ein Recherche-Agent (Opus, hoch) und eigene Messungen; **im Produktcode ist nichts geändert**, die Numba-Kerne liegen als Spike in `spikes/numba_bruecke/` (Numba ist keine Abhängigkeit des Projekts; getrennte Umgebung im Arbeitsordner, Numba 0.68.1 BSD, llvmlite 0.50.0 BSD-2 und Apache-2.0 mit LLVM-Ausnahme, aus den Paketangaben gelesen).
Messungen: 1 mm, `test1_kragarm`, Ryzen 5 3600 (6 Kerne, 12 Threads), Median.

**1. Recherche (Agent, Quellen nicht von mir geprüft):** Ein Sprachwechsel lohnt nicht; Voxwerk liegt mit 18.300 Elementen je Sekunde und Iteration (318.087 Elemente) auf der CPU etwa gleichauf mit einem Mehrgitter-Code in MATLAB (TOP3D_XL, rund 20.100, andere Aufgabe). Der Rückstand liegt beim Speicher (Zahl aus dem Auftrag 16 GB je Million Elemente gegen höchstens 0,5 GB bei TOP3D_XL). Faktor 10 oder mehr nur mit GPU (fast ein Neubau, CUDA/NVIDIA; RDNA1 fehlt laut Agent in AMDs Windows-Liste für das HIP SDK, nicht nachgeprüft). Bericht: `recherche_spracheericht.md` im Arbeitsordner. NX (zweiter Agent): Siemens veröffentlicht keine Methode; übertragbar sind nur Bedienideen (Geschwindigkeit/Genauigkeit-Regler, Live-Vorschau mit Abbruch, getrennter Nachweislauf).
**Die Vermutung des Agents, der Überhangfilter hänge am GIL und am Aufrufaufwand, ist falsch:** Drei getrennte Prozesse gleichzeitig (kein GIL) brauchten je 6,5 bis 7,2 s statt 3,84 s (1,8-fach langsamer), und `np.add` auf einem Schichtfeld kostet 3,4 µs im Cache gegen 19,6 µs aus dem RAM bei vernachlässigbarem Aufrufaufwand: speichergebunden.

**2. Speicher je Phase (1 mm, 318.087 Elemente, Spitze des Prozesses):** Aufgabe 0,3 GB; Operator mit Nichtnullmuster gebaut 1,41 GB (Spitze 2,50 GB; Muster: `indices` 0,29 + `datamap` 0,68 GB, 78.759.360 Nichtnullen; Mehrgitter-Struktur 0,41 GB); nach der ersten Auswertung 1,94 GB (Spitze 3,81 GB), nach der zweiten Spitze 3,90 GB. Das sind **12,3 GB je Million Elemente** an dieser Stelle (der Begrenzer rechnet mit 16,1 aus dem größeren von zwei Messpunkten). Die Spitze liegt über dem Dauerwert: Das Zusammenbauen und der Aufbau der Hierarchie belegen kurz Zwischenfelder. Nicht aufgeschlüsselt: der Überhangfilter und die Festigkeitsvektoren im Einzelnen.

**3. Abbruchkriterium (Auswertung vorhandener Läufe, nichts neu gerechnet):** Beim vollen 1-mm-Lauf bleibt c ab Iteration 104 innerhalb 1 % des Endwerts (Zeit bis dahin 1.822 von 2.577 s, 29 % gespart), ab 108 innerhalb 0,5 %. Der Entwurf ändert sich aber weiter (RMS der Änderung 0,006 am Ende, größte Änderung nach wie vor an der Bewegungsgrenze 0,2): Ein Abbruch nach c allein verschenkt Topologiegenauigkeit. Bei 2 mm: innerhalb 1 % ab Iteration 137.

**4. float32 im Vorkonditionierer (Messung, nicht eingebaut):** Ein V-Zyklus braucht in float32 375 statt 614 ms (1,64-fach), das Matrix-Vektor-Produkt der feinen Matrix 33 statt 54 ms. Aber das CG mit dem float32-Zyklus brauchte **63 statt 17 Schritte** (28,4 gegen 11,5 s): netto 2,5-fach langsamer. Ein Entwurf mit Zufallsdichten 0,3 bis 1 (nicht der echte Kontrast); als Ursache vermutet, nicht untersucht. Mit der Abweichung von „float64" aus CLAUDE.md lohnt sich das in dieser Form nicht.

**5. Numba-Kern für den Brückenterm des Überhangfilters (Spike `spikes/numba_bruecke/`, echter Entwurf aus dem 1-mm-Checkpoint, 25 Schichten mit Anker):** Ein Kern je Zelle (alle Brückenpaare in einem Zug, vorzeitiger Abbruch, sobald die Summe 1 erreicht).
- **Vorwärts** (`_bruecke`): NumPy 1.783 ms -> Numba 1 Thread 1.125 ms, 4 Threads 373 ms (5,2-fach), 6 Threads 291 ms (6,7), 12 Threads 204 ms (**9,5-fach**), **bitgleich** (Abweichung 0).
- **Rückwärts** (Gewichte, `_brueckengewichte`): NumPy seriell 3.808 ms -> 1 Thread 5.791 ms (langsamer), 4 Threads 1.818 ms (2,8-fach), 12 Threads 1.076 ms (**4,8-fach**); Abweichung der Rückwärtsergebnisse gegen NumPy 1,1e-15 relativ (nicht bitgleich).
- **Hochrechnung auf den Lauf (Schätzung, nicht gemessen):** Die Kette vorwärts (1,45 s je Aufruf, 2,35 Aufrufe je Iteration) und rückwärts (3,9 s) würden bei 4 bis 12 Threads um etwa 4 bis 5 s je Iteration kürzer (von 17,4 s), also etwa 25 bis 30 %. Ein ganzer Lauf mit dem Kern ist **nicht** gemessen. Ein früherer Numba-Versuch (27.10.) war 15,6 % langsamer, weil die großen Zwischenfelder blieben; hier entfallen sie.
- Als Abhängigkeit braucht das die Freigabe des Nutzers (Skill `lizenzpruefung`, Eintrag in `docs/stueckliste.md`); Numba-Cache und Installer sind ungeprüft.

**6. Matrixfreier feinster Operator mit Numba (Spike im Arbeitsordner):** Matrix-Vektor-Produkt über Elemente (acht Farben ohne Schreibkonflikte), 318.087 Elemente: 86 ms (1 Thread), 27 ms (4), 23 ms (6), **18,5 ms (12)** gegen 40 ms für das heutige `ParallelCsr` (4 Threads) und 80 ms für scipy seriell; Abweichung 8e-16 relativ. Spart die feinste CSR-Matrix (0,88 GB) und den Zusammenbau (0,86 s je Iteration). **Nicht gemessen:** Randbedingungen, Federlager, Galerkin-Stufe aus Elementen, ganzer Löser, ganzer Lauf.

**7. filasim.com (Agent, Quellen nicht von mir geprüft):** Kostenlose Browser-App von Stefan Hermann (CNC Kitchen), FEM und Infill-/Topologieoptimierung, AGPL-3.0 laut Haftungstext (Repository nicht auffindbar), Voxel-Hexaeder bis 4 Mio. Zellen, SIMP p = 3, Infill homogenisiert (nur Muster cubic), Überhangwinkel nur „advisory", getrennte Sicherheitsfaktoren für Material und Schichthaftung, 3MF-Export. Materialtabelle ohne Quelle und Lizenz (PLA E 3.500, Festigkeit 50, in z 35 MPa) -- **nicht als Werkstoffquelle verwendbar**. Wegen der AGPL kein Code übernehmen. Ideen aus öffentlichen Beschreibungen: getrennte Sicherheitsfaktoren mit Anzeige des Maßgebenden, Ziel „Sicherheitsfaktor erreichen, Masse minimal", Orientierungs-Sweep. Bericht: `recherche_filasimericht.md`.

### Nachtrag 17.11.2026 (Ende): Gitterfolge mit 80 Iterationen, Prüfung der GPU-Aussagen

**Gitterfolge 2 mm -> 1 mm mit 80 statt 40 Iterationen** (`spike_gitterfolge.py`, gleicher Ablauf, Start Iteration 100): Zeit der feinen Stufe 1.749 s (plus rund 300 s für den 2-mm-Lauf, zusammen rund 2.050 s gegen 2.577 s: nur noch **20 % schneller**). c der Schleife 8,410 gegen 8,449 des vollen Laufs (-0,5 %, also besser). **Gedruckter Entwurf** 7,137 N*mm gegen 6,927 (**+3,0 %**, nach 40 Iterationen +3,3 %), Masse +0,04 % gegen das Ziel, Festigkeitsbedingung 0,067 (voll 0,061). Binarisierte Topologie: IoU 0,78 gegen den vollen Lauf, 28.344 von 318.087 Elementen verschieden (nach 40 Iterationen 0,78 und 27.678). **Mehr Iterationen schließen die Lücke nicht**: Die Topologie bleibt eine andere, die Gitterfolge liefert eine gleichwertige Zielfunktion, aber nicht dasselbe Bauteil, und spart bei 80 Iterationen nur ein Fünftel. Zusammen mit dem ersten Versuch vom 27.10.2026 ist das ein zweiter Befund in dieselbe Richtung. Eine Schnellvorschau (40 Iterationen, rund 2,6-fach schneller) bleibt möglich, ein Ersatz für den vollen Lauf ist es nicht. Nicht geprüft: Ort der höchsten Auslastung, gekippte Zellen, andere Bauteile.

**GPU-Aussagen aus KI-Chats des Nutzers (drei Agenten, Quellen nicht von mir geprüft):**
- **Siemens NX:** Belegt ist nur die Folie (Heine Foss, Nov. 2022, Seite 6): der Lauf geht auf die „fastest local hardware, ie the GPU or CPU", zuerst GPU, abhängig vom GPU-Speicher und der Modellgröße. NVIDIA/CUDA, Rückfall bei AMD, Hinweis unten rechts im Fenster, Arbeitsteilung GPU/CPU: **nicht belegt**. Die Community-Seite war nicht abrufbar. ZLUDA ist nicht eingestellt (Stand 2026 weiterentwickelt), ob es für NX taugt, ist nicht belegt.
- **Altair OptiStruct/Inspire:** Die GPU-Seite (HyperWorks 2026) nennt nur NVIDIA/CUDA (Kepler bis Volta, Tesla/Quadro) und verlangt fp64; AMD kommt nicht vor (Negativaussage, nicht beweisbar). GPU-fähig sind Gleichungslöser (linear statisch und „optimization": MUMPS, BCS, PCG); die Topologieoptimierung wird nicht namentlich genannt. Siemens hat Altair Ende März 2025 übernommen (rund 10 Mrd. USD); eine gemeinsame Solver-Basis mit NX ist **nicht belegt**. „Bis zu 10-mal schneller" ist eine Altair-Mitteilung von 2019 (Quadro GV100 gegen zwei Xeon), gemessen an Gleichungslösern, nicht an der Topologieoptimierung.
- **Dassault:** SolidWorks-Topologieoptimierung läuft laut Hilfe und Fachpresse auf der CPU. Abaqus nutzt NVIDIA-CUDA (direkter Löser seit 6.11, Multi-GPU-AMG seit 2025, jeweils nur NVIDIA); Tosca mit Abaqus-GPU wird nirgends erwähnt. „GPU zählt wie ein CPU-Kern" nur für Abaqus 2017 belegt.
- **„CUDA ist alleiniger Industriestandard":** widerlegt. Ansys Mechanical unterstützt AMD Instinct über ROCm seit 2022 R2; die Hilfe empfiehlt für den direkten Löser Karten mit hoher FP64-Leistung und mindestens 16 GB (Linux). Ansys Discovery 2026 R1 läuft über HIP auf Radeon, STAR-CCM+ auf AMD Instinct (beides keine Strukturoptimierung). Eine kommerzielle Topologieoptimierung auf AMD ist nicht gefunden.
- **Für Voxwerk (RX 5700, 8 GB):** Keine Herstellerliste nennt eine Consumer-Radeon; direkte GPU-Löser verlangen FP64 und 16 GB. Meine eigene Messung zeigt zudem, dass float32 im Vorkonditionierer das CG in dieser Form von 17 auf 63 Schritte treibt (siehe oben). Folgerung: die CPU-Wege (Numba-Kern für den Überhangfilter, matrixfreier Operator) vor einer GPU-Variante messen; Hersteller und Schicht (Vulkan, OpenCL, CUDA) erst nach der Entscheidung zu float32 und zur Kundenhardware.

### Nachtrag 17.11.2026 (spät): Numba-Kern für den Brückenterm im Produkt, ganzer 1-mm-Lauf

**Umgesetzt (Tests zuerst: `tests/test_ueberhang_numba.py`, 33 Tests):** `manufacturing/bruecke_kerne.py` mit Kernen für den Brückenterm des Überhangfilters (vorwärts `vor_kern`, rückwärts `rueck_kern`; je Zelle in einem Zug, parallel über Zeilen, vorzeitiger Abbruch bei geradem `P`, wenn die Summe 1 erreicht). `Ueberhangfilter(..., kern="automatisch")`: `automatisch` nimmt Numba, wenn installiert, sonst NumPy; ausdrücklich `numba` ohne Numba ist ein Fehler, kein stiller Rückfall; der Lauf meldet den Kern (nur im FDM-Modus: „Rechenkern Brückenterm: Numba 0.68.1 mit 12 Threads"). Mit dem Kern laufen die Schichten nicht zusätzlich auf Threads (`_gewichte_voraus`). NaN bei ungeradem oder nichtganzem `P` bleibt NaN wie in NumPy. Numba ist optional (Extra `schnell`, `pyproject.toml`); Lizenzen aus den Paketdateien gelesen und in `docs/stueckliste.md` eingetragen (Numba BSD-2, llvmlite BSD-2 und Apache-2.0 mit LLVM-Ausnahme, `llvmlite.dll` 120 MB). Numba 0.68.1 steht jetzt in der Umgebung `so`.
**Geprüft:** Vorwärts **bitgleich** zu NumPy, Rückwärts auf 1e-12 relativ (gemessen 1e-15), andere Strafexponenten (7, 2,5, 3, 8), Gradiententest gegen Differenzen, kein Thread-Pool mit dem Kern; 356 vorhandene Überhang-Tests laufen weiter; ganze Suite 4662 bestanden, 1 übersprungen (ein Test des isotropen Modus meldete die neue Zeile mit dem Wort „Brücke"; die Zeile steht jetzt nur im FDM-Modus).
**Ganzer 1-mm-Lauf** (`test1_kragarm`, 150 Iterationen, `--kein-nachweis --kein-original --keine-nachrechnung`, Wanduhr, nacheinander): Schleife **2.577 -> 1.892 s (-26,6 %)**, ganzer Lauf 2.624 -> **2.031 s (-22,6 %)**, Iteration (Median) 16,97 -> 12,04 s; Kette vorwärts 1,45 -> 0,20 s, rückwärts 3,9 -> 1,20 s. Je Iteration jetzt: Zustandslösung 5,9 s, Festigkeit 2,6 s, **MMA 2,4 s**, Kette 1,4 s. **Ergebnis gleich:** c am Ende 8,449312 gegen 8,449322 (1e-6 relativ), binarisiert **1 von 318.087 Elementen verschieden**, Dichtefeld höchstens 5e-3, Urteil „beanstandet" wie vorher; die Abweichung wächst wie bei F1 und F3 aus der Rundung (ab Iteration 21 über 1e-12, ab 136 über 1e-6). Der Lauf endet mit einem Urteil (Exit 2), der Netzfehler vom Morgen kommt nicht mehr vor.
**Annahmen und offen:** (1) Der Vergleichslauf (2.577 s) ist der vom Nachmittag, vor dem Thread-Vorlauf (`272bc11`); der Gewinn gegen den Stand mit Threads ist kleiner (rückwärts 3,0 -> 1,2 s). (2) Nicht gemessen: andere Bauteile (T13), die Einlaufzeit der Übersetzung beim ersten Aufruf (D3), der Numba-Cache in einem schreibgeschützten Programmordner (D1), Numba-Threads gegen die 4 Löser-Threads (T5). (3) Vorzeitiger Abbruch nutzt, dass alle Summanden bei geradem `P` nicht negativ sind; bei ungeradem `P` aus. (4) Als Nächstes nach der Messung: MMA (20 % der Iteration) und Festigkeit (T4).

### Nachtrag 18.11.2026: Abarbeitung der Testliste (Beschleunigung und Speicher)

Auftrag des Nutzers: alle Punkte der Liste nacheinander abarbeiten (`docs/beschleunigung_und_speicher.md`). Je Punkt Tests zuerst, Messung, Commit; Ergebnisse stehen dort in der Tabelle, hier die Zahlen im Zusammenhang.

**Umgesetzt**
- **S1 Zusammenbau blockweise** (`d56f89e`): `ZUSAMMENBAU_BLOCK` = 8.192 Elemente, Elemente in derselben Reihenfolge, **bitgleich**; 1 mm: Spitze der NumPy-Felder 2.003 -> 673 MB, Zeit 902 -> 933 ms (+3 %).
- **T4 MMA mit Numba** (`fd1b7d3`): `optimize/mma_kern.py`, `MmaOptimierer(kern="automatisch")`; gleicher Algorithmus wie `subsolv` in pyMOTO, Summen über die Variablen in 16 festen Teilstücken (Ergebnis unabhängig von der Threadzahl, getestet mit 1, 3 und allen Threads); Abweichung gegen pyMOTO unter 1e-9 (Teilproblem, 36 Fälle) und unter 1e-7 über sechs MMA-Schritte samt Zustand. Teilproblem mit 268.550 Variablen und harten Zufallsgradienten: **7,79 -> 1,30 s (6-fach)**. Kalt übersetzen dauert 15 s (einmal je Rechner, danach Cache).
- **S10 Knopf „Trotzdem rechnen"** (`79331ed`): Lehnt der Speicherbegrenzer einen Lauf ab, fragt das Fenster mit dem Knopf (Hinweis auf Auslagern und Verlangsamung); bei Ja startet der Lauf mit `speicher_ignorieren=True`. Keine Zeitschätzung in der Frage.
- **R1 Meldung nach der Umschaltung** (`7470d88`): Scheitert der Löser am erodierten Entwurf, nennt die Meldung die Zahl der nicht getragenen Lastknoten und die Abhilfe.

**Versucht und zurückgenommen**
- **S2 Speicher vor dem Nachweis freigeben** (`53573c6`, zurückgenommen mit `71fb1bf`): Vorher-Nachher bei 1 mm: 2,07 -> 2,05 GB vor dem Nachweis, also keine Wirkung. `gc.get_referrers` zeigt, dass `Funktionale` weiter von `RobusteFormulierung` und von Frames in `fuehre_lauf_aus` und `fuehre_festigkeitslauf_aus` gehalten wird; warum die Frames leben, ist nicht geklärt. Der Nachweis hebt die Prozessspitze bei 1 mm auf 6,93 GB.

**Gemessen, nicht übernommen**
- **T16 Lösertoleranz 1e-3 statt 1e-4** (2 mm, 150 Iterationen): 20 % weniger Schritte (zustand 1.388 -> 1.018, adjungiert 895 -> 568), Schleife 247 -> 204 s, aber c am Ende +1,6 %, 469 von 46.800 Elementen binarisiert verschieden: nicht übernommen.
- **T13 Kopfhalter:** Brückenterm klein (NumPy 76 ms vorwärts, 287 ms Gewichte, 63 Schichten); der Numba-Kern ist mit 12 Threads gleich schnell (1,0-fach), mit 1 Thread 0,3-fach. Dort ist der Löser der Engpass.
- **R3 Prüfkosten Zusammenhang:** 32 ms bei gleichem Entwurf, rund 0,2 s bei neuem (Vorwärtsrechnung) bei 1 mm.
- **D3 Einlaufzeit Numba:** kalt 19,5 s (davon MMA 15,3 s), mit Cache 3,1 s, Import 0,5 s.
- **S4 Potenzial:** Kopfhalter 147,6 Mio. -> 55,0 Mio. Nichtnullen (-63 %), Freiheitsgrade -62 %; `test1` bei 2 mm -30 % bzw. -28 %.
- T5, T6, T7: beantwortet oder bewusst nicht umgesetzt (Begründung in der Tabelle).

**Nicht umgesetzt (brauchen Entwurf oder Freigabe, Begründung im Dokument):** S4/S15 leere Elemente und kompakte Nummerierung, S5 matrixfreier Feinoperator, S16 bis S18 Mehrgitter-Varianten (S18 nicht gemessen), T8 bis T11 (Abbruch, Live-Vorschau, Regler, Schnellvorschau), G1 bis G3 (GPU, v2), P1 bis P4 (Produktideen), S3, S7 bis S9, S11 bis S14, T12, T14, T15, D1, D2.

**Ganzer 1-mm-Lauf nach der Abarbeitung** (`test1_kragarm`, 150 Iterationen, `--kein-nachweis --kein-original --keine-nachrechnung`, Wanduhr, nacheinander): Numba-Kern für den Brückenterm und Numba-MMA zusammen: ganzer Lauf **2.624 -> 1.644 s (-37,4 %)**, Schleife **2.577 -> 1.504 s (-41,6 %)**, Iteration (Median) 16,97 -> 9,70 s. Je Iteration: Zustandslösung 5,5 s, Festigkeit 2,4 s, Kette 1,3 s (vorwärts 0,19, rückwärts 1,13), **MMA 0,43 s** (vorher 2,37 s). **Ergebnis gleich:** c am Ende 8,449312 (Bezug 8,449312), binarisiert **0 von 318.087 Elementen verschieden** gegen den Lauf vom Nachmittag, Urteil „beanstandet" wie vorher. Der größte Block ist jetzt die Zustandslösung (57 % der Iteration), danach die Festigkeit (25 %): Tempo bei großen Bauteilen hängt nun am Löser und am Speicher (S4, S5 der Testliste).

### Nachtrag 18.11.2026: S2 und S4 (Nutzer gab S4 und S5 frei, S2 untersuchen)

**S2 gefunden und behoben.** `pymoto.modules.autodiff` bewahrt zwei Importfehler (`_jax_error`, `_autograd_error`) mit Rückverfolgung auf Modulebene auf; deren Frames reichen über `f_back` zum ersten Aufrufer von `lade()`, also bis in `FEOperator.__init__`, `baue_funktionale`, `fuehre_lauf_aus`. Der erste Operator eines Prozesses blieb samt Funktionalen bis zum Programmende liegen (in der Oberfläche der des ersten Laufs). `lade()` löscht diese Rückverfolgungen (Test im frischen Prozess). Mit der Freigabe der Verweise vor dem Nachweis: Prozessspeicher vor dem Nachweis bei 1 mm **2,05 → 0,56 GB**. Commit `6bf3911`.

**S4 umgesetzt** (Zahlen in `docs/beschleunigung_und_speicher.md`, Zeile S4): leere Zonen liegen nicht mehr im FE-System. Kopfhalter: Nichtnullen 147,6 → 58,5 Mio., Lösung 10,3 → 5,3 s, Speicher 4,59 → 2,57 GB, c +1,4e-7. Ganze Suite grün bis auf einen Test mit Vorlage ohne Maske (angepasst). **Annahmen, die bleiben:** (1) das E_min der leeren Elemente trug nichts Wesentliches (c-Abweichung 1e-7 gemessen, nicht über einen ganzen Lauf); (2) aktive Teile ohne Lager sind hier ohne Last bedeutungslos (Fehler bei Last darauf).

**S5 umgesetzt.** Matrixfreier Feinoperator (`fem/matrixfrei.py`, Numba, optional): Zustandslösung bei 1 mm im Dauerbetrieb 4,75 → 2,8 s. Ganzer 1-mm-Lauf mit S4 und S5: **1.644 → 1.130 s (−31 %)**, Iteration 9,70 → 6,50 s; Ergebnis **nicht bitgleich** (c am Ende +1,1e-3, 0,2 % der Elemente binarisiert anders, Urteil gleich). Ganze Suite 4.772 Tests grün, Ruff sauber. **Annahmen, die bleiben:** (1) die Abweichung des Endergebnisses ist Störungswachstum und keine Verschlechterung; belegt nur durch den einen Lauf, nicht durch mehrere Störungen; (2) Kopfhalter und Wandwinkel noch nicht über einen ganzen Lauf gemessen. **Offen:** Meldung des Rechenkerns im Lauf (wie beim Brückenterm), Konzept/Bericht-Eintrag der neuen Programmkonstante `KNOTEN_BLOCK` = 2048.

**Kopfhalter, ganzer Lauf mit S4 und S5 (18.11.2026)** (599.950 Elemente, 63 % leer, Voxel 1,75 mm, 150 Iterationen verlangt, ohne Nachweis): Die ersten 50 Iterationen (vor dem Umschalten auf b1n) brauchen **599 s statt 1.186 s mit dem Stand `73998c2` (Median 13,5 gegen 27,3 s, 2,0-fach)**; der Lauf bricht wie vorher bei Iteration 62 bis 63 ab (12 bis 13 Iterationen nach dem Umschalten bei 50, c springt von 8.600 auf über 300.000, Meldung R1: 901 Lastknoten ohne Lager im erodierten Entwurf). **Der Abbruch ist also nicht neu und keine Folge von S4/S5**: Das Gitter (1,75 mm) löst nur 5,25 mm auf, verlangt sind 1,8 mm; Abhilfe laut Meldung: kleinere Voxelkante oder Mindestdicke aus. Die Vorabprüfung beim Umschalten (`lastweg_unterbrochen`) hat bestanden, die Erosion bricht den Lastweg erst danach. **Offen:** eine Prüfung auch in den Iterationen nach dem Umschalten (Rückfall auf den Entwurf vor der Erosion statt Abbruch).

**Kopfhalter, ganzer Lauf mit Rückfall (18.11.2026, Commit `4271c77`)** (ohne Nachweis, Original und Nachrechnung): Der Lauf rechnet zweimal: erst mit Festigkeitsbedingung (150 Iterationen, G = 4,945 am Ende, nicht einzuhalten, c 12.972, V 0,129), dann verworfen und **ohne Bedingung neu** (150 Iterationen). Der erste Lauf kam durch; **der zweite brach vorher bei Iteration 62 bis 63 ab (Lastweg im erodierten Entwurf gerissen)**. Mit dem Rückfall schaltet er in Iteration 63 von b1n auf die Kette ohne b1n zurück und läuft zu Ende: c 7.682, V 0,1500 (Ziel erreicht). Gesamtdauer 6.040 s (101 Minuten, zwei Läufe). **Befund:** Festigkeit am binarisierten Ergebnis 3,29 (überschritten, führend Druck in der Schichtebene, Kennwerte angesetzt), Netz 212.339 mm³ gegen 217.415 mm³ Ziel (−2,3 %), **0,19 % der geschnittenen Fläche dünner als 1,8 mm (472 Stellen in 550 Schichten)**, Urteil beanstandet. Dünne Stellen gibt es also, aber wenige. Annahme: Das Ergebnis hängt an der Rückfallstelle (Iteration 63); ein anderes Bauteil kann anders ausgehen.

### Nachtrag 18.11.2026 (abends): Speicherbegrenzer neu kalibriert (S7), Kopfhalter ohne Nachweis

**S7.** Neue Messbasis (Zahlen in `docs/beschleunigung_und_speicher.md`, Zeile S7 und im Modulkopf von `optimize/speichergrenze.py`): Spitze der Optimierung höchstens 9,1 GB je Million Elemente an fünf Punkten, angesetzt 11,0 (vorher 16,1); Nachweis 7,5 GB (gemessen 5,3 und 5,4, vorher 10,5); Rest nach der Optimierung 0,2 (vorher 0,4). Tests an die neuen Messpunkte gebunden (Reserve mindestens 10 %). **Annahmen, die bleiben:** vier Bauteile, kurze Läufe (5 Iterationen) und ein ganzer Kragarm-Lauf; der Kopfhalter-Nachweis fehlt.

**Neue Befunde:** (1) Das Ergebnisnetz des Kopfhalters ist nicht wasserdicht (3 Kanten ohne zwei Dreiecke), der Nachweis bricht sofort ab; das erklärt vermutlich den früheren Hänger, geprüft ist es nicht. (2) Die Festigkeitsbedingung wirkt am Kopfhalter nicht: G am Ende des ersten Durchgangs 4,9 / 5,2 / 6,2 bei 85 / 60 / 40 % Reduktion, die Auslastung des Ergebnisses bleibt bei 3,28 (voller Entwurfsraum 0,49), Spitze in allen Läufen am selben Element, einer 7 mm dicken Druckstrebe. Ursache offen (Verlauf von G, Gradiententest). (3) Nachweis am Kragarm 1 mm: 278 s fortgesetzt, 1.132 s im ganzen Lauf.

### Nachtrag 18.11.2026 (abends): Undichtes Kopfhalter-Netz behoben, Kopfhalter-Nachweis gemessen

**Ursache des "Netz nicht wasserdicht" beim Kopfhalter.** Das Netz vor dem CAD-Boolean ist in allen sechs geprüften Ergebnissen dicht (`ergebnis_optimiert.stl`); nach dem Boolean hatten zwei von vier Kopfhalter-Ergebnissen zwei Kanten mit vier Flächen (z. B. bei x = 0, einer CAD-Außenfläche). `manifold3d` ist topologisch sauber, aber zwei Flächenstücke können geometrisch genau auf einer Kante liegen; beim Zusammenführen der Eckpunkte (STL, Vernetzer) entsteht die Kante mit vier Flächen. Reproduziert am gespeicherten Dichtefeld mit `fertiges_netz` und denselben Einstellungen. **Behoben** in `postprocess/boolean.py`: Das Ergebnis wird so geprüft, wie es gespeichert wird (float32, Eckpunkte zusammengeführt, `ist_dicht_nach_stl`); ist es nicht dicht, wiederholt sich der Boolean mit dem um 1 µm diagonal verschobenen Netz (`BOOLEAN_VERSATZ_MM`, bis zu vier Versuche; gemessen lösten 0,1 bis 10 µm in x den Fall, y oder z allein nicht). Hilft nichts, steht eine Warnung im Ergebnis (`warnung_undicht`). Formabweichung unter 2 µm.

**Kopfhalter-Nachweis zum ersten Mal gemessen:** 1.457 s (24 Minuten), Spitze 9,14 GB, 271.763 Tetraeder, 1.245.792 Freiheitsgrade, CG mit AMG 368 Iterationen, Restresiduum 9,7e-9. Nachgiebigkeit am Netz +5,6 %, **Auslastung am Netz 5,43 gegen 3,29 im Voxelmodell (+65 %)**. Der frühere "Hänger" von 30 Minuten bei 10,9 GB war vermutlich dieser Nachweis selbst. **Speicherbegrenzer:** Nachweis zurück auf 10,5 GB (gemessen 5,3, 5,4, 9,1), vier Tests zum Startwert der Voxelkante an die neue Kalibrierung angepasst (16 statt 24 GB frei). **Annahme:** Der Boolean-Fix ist an zwei Kopfhalter-Ergebnissen geprüft; ob andere Bauteile andere Kantenlagen brauchen, zeigt erst die Praxis (die Warnung meldet es).

### Nachtrag 18.11.2026 (nachts): Festigkeitsbedingung am Kopfhalter, Messung

**Messung** (Skripte im Scratchpad `mess_g.py`, `grad_kh.py`; Kopfhalter 85 %, erster Durchgang, 70 Auswertungen, G und Ort des Maximums je Iteration): G ist **bei p = 1,0 erfüllt (0,97)** und **springt bei jeder Erhöhung des Strafexponenten**: p 1,0→1,5 (Iteration 10) G 0,99→1,60; 1,5→2,0 (Iteration 20) 1,21→3,42 mit 13 % der Elemente über 1; 2,0→2,5 (30) 3,4→5,0; 2,5→3,0 (40) 4,8→5,75. Ab Iteration 55 bleibt G bei etwa 5,1 stehen (Ende 4,9). Das Maximum sitzt ab Iteration 15 immer in derselben Strebe (Element 560022 = (45, 87, 60)), Mode 4. **Gradiententest** am Entwurf der Iteration 60 (Kette ohne b1n, p = 3, beta = 4): G analytisch gegen Differenzenquotient 1,0019 und 0,9997, Nachgiebigkeit 1,0000 und 1,0002. **Die Ableitung stimmt; der Fehler liegt nicht in ihr.**

**Hypothese (nicht bewiesen):** Mit steigendem p sterben graue Elemente (Steifigkeit ρ^p), der Entwurf fällt auf eine schlanke Strebe zusammen, und neues Material neben ihr hat bei ρ nahe 0 fast keine Empfindlichkeit (die Ableitung der Steifigkeit trägt den Faktor ρ^(p-1)); MMA kann die Bedingung dann mit Schritten von 0,2 nicht mehr zurückholen. Das erklärt, warum 40 % Reduktion (G = 6,2) nicht besser ist als 85 %. **Vorschlag, nicht umgesetzt (ändert die Fortführung im Konzept):** p erst erhöhen, wenn G im Rahmen ist, oder in kleineren Schritten. Prüfen am Kopfhalter.

**Versuch kleinere p-Schritte (18.11.2026, nachts), Kopfhalter 40 % Reduktion (Lösung existiert: gleichmäßig verdünnt etwa 0,8 Auslastung):** p in Schritten von 0,25 alle 10 Iterationen statt 0,5 (p = 3 ab Iteration 80). **Ergebnis negativ:** G 0,98 bei p = 1,0 bis 1,25; 1,2 bei 1,5; 2,2 bei 1,75; 3,4 bei 2,0; 4,6 bei 2,25; 4,8 bei 2,5; 5,0 bei 2,75; **5,2 bei 3,0** (Volumen 0,6 gehalten), dieselbe Höhe wie mit den großen Schritten (5,1 bis 6,2). Die Größe des Sprungs ist also **nicht** die Ursache. Dazu: Derselbe Entwurf (Iteration 20 des 85-%-Laufs) bei p = 1,0 / 1,5 / 2,0 / 3,0 ausgewertet ergibt höchste Auslastung 0,95 / 1,19 / 3,46 / 31,7 (Elemente über 1: 0 / 0 / 13 / 69 %); der Sprung im Lauf entsteht fast ganz durch p allein. **Beobachtung:** Ab p = 1,75 holt MMA G nicht mehr zurück, auch wenn das Volumen Spielraum lässt. Die Ableitung stimmt (Gradiententest). **Offen, nächste Versuche:** (a) die Bedingung erst auf dem scharfen Entwurf des Laufs ohne Bedingung einschalten (Fortsetzung bei p = 3), (b) Spannungsexponent q und P der P-Norm prüfen, (c) ob die Bewegungsgrenze 0,2 oder die gedämpfte Normierung c_k das Zurückholen verhindert. Die Hypothese "Sprunggröße" ist damit verworfen, die Hypothese "keine Empfindlichkeit in leeren Bereichen" nicht geprüft.

**Festigkeitsbedingung am Kopfhalter: weitere Versuche (18.11.2026, nachts), 40 % Reduktion.** (a) *Bedingung erst auf dem scharfen Entwurf einschalten* (Start aus dem Lauf ohne Bedingung, p = 3, beta = 16, Bewegungsgrenze 0,2): G steigt von 5,1 auf 10 bis 13, c verdoppelt sich, der Entwurf springt (dx = 0,2 in jeder Iteration). (b) *Bewegungsgrenze 0,05* am selben Start: stabil (c etwa 6.500, V 0,598), aber **G bleibt 50 Iterationen bei 5,14**. (c) *Empfindlichkeit von G* (`dg_ort.py`): am scharfen Entwurf \|dG\|₁ = 1,25, bei Schritt 0,05 in jedem Element höchstens 0,063 Abnahme; die Umgebung der Strebe (13³ Voxel) trägt 0,04 %. Am Entwurf der Iteration 20 (p = 2, beta = 1) ist \|dG\|₁ = 26,3 (20-fach), mögliche Abnahme 1,3, Strebenumgebung 5 %. **Schluss:** Die Empfindlichkeit der Bedingung fällt, wenn der Entwurf scharf wird (p und beta steigen); MMA findet dann keinen Zug mehr. Die Bedingung wirkt nur bei weichem p und beta (G = 0,97 bei p = 1,0). Zusammen mit den Versuchen davor: Die Ursache liegt nicht in der Ableitung (Gradiententest stimmt), nicht in der Größe der p-Schritte und nicht im Zeitpunkt des Einschaltens. **Annahme, nicht geprüft:** Die Projektion (beta) und SIMP (p) nehmen neuem Material neben der Strebe seine Wirkung auf G; mögliche Wege (Spannungsrelaxation, G schon bei weichem p an das Ziel bringen, andere Normierung) brauchen eine Konzeptentscheidung.

**Festigkeitsbedingung an einem anderen Teil: Test-1-Kragarm, 2 mm, Last 1.500 N statt 100 N (18./19.11.2026).** Mit 100 N bindet die Bedingung nie (Auslastung des vollen Raums 0,020, selbst bei 85 % Reduktion 0,076). Mit 1.500 N (voller Raum 0,302), erster Durchgang mit Bedingung: **60 %:** G springt bei jeder p-Stufe (0,32 / 0,37 / 0,47 / 0,80 bei p = 1,0 / 1,5 / 2,0 / 3,0), erholt sich und endet bei 0,73 (hält); **75 %:** G 0,40 bei p = 1,0, 0,87 bei p = 2,0, 1,6 bei p = 2,5, endet bei 1,64 und pendelt in der b1n-Phase (c bis 19.028); verworfen, Lauf ohne Bedingung liefert binarisiert Auslastung 0,851; **85 %:** G 0,53 bei p = 1,0, 2,0 bis 4,8 bei p = 2 bis 2,5 (bis 72 % der Elemente über 1), endet bei 1,18; verworfen, Lauf ohne Bedingung liefert 1,136. **Befund:** Dasselbe Muster wie am Kopfhalter (Sprung von G bei steigendem p), aber mit teilweiser Erholung; die Bedingung verbessert das Ergebnis nicht gegenüber dem Lauf ohne sie (75 %: G 1,64 gegen Auslastung 0,85, verschiedene Größen, nur Hinweis). Das Teil allein ist also nicht die Ursache. **Faustregel aus zwei Punkten (nicht belegt):** Auslastung des Ergebnisses ungefähr gleich Auslastung des vollen Raums geteilt durch V^0,72 (75 %: 0,85, 85 %: 1,14 gemessen); Grenze 1 bei etwa 80 % Reduktion. Beim Kopfhalter versagt sie (vorhergesagt 63 % Reduktion, gemessen schon bei 40 % Auslastung 3,28; einzelne Druckstrebe).

**Faustregel für die schnelle Analyse an drei Teilen geprüft (19.11.2026).** Verhältnis R = Auslastung des Ergebnisses (Lauf ohne Festigkeitsbedingung, binarisiert) / Auslastung des vollen Entwurfsraums, bei V = 0,60 / 0,40 / 0,25 / 0,15 (Reduktion 40 / 60 / 75 / 85 %): **Test-1-Kragarm** (2 mm) 1,10 / 1,70 / 2,85 / 3,80; **Winkel** (1 mm) 1,13 / 1,33 / 1,66 / 2,12; **x_achse** (1,33 mm, zwei Lastfälle) 1,46 / 2,14 / 3,38 / 5,65; **Kopfhalter** 6,65 bei allen V (einzelne Druckstrebe). Die Faustregel R = V^-0,72 (1,44 / 1,93 / 2,71 / 3,92) trifft nur den Kragarm bei hoher Reduktion; Winkel liegt 1,3- bis 1,9-fach darunter, x_achse bei 85 % 1,4-fach darüber. Der Exponent a in R = V^-a läuft von 0,24 bis 0,40 (Winkel) und 0,74 bis 0,91 (x_achse), beim Kragarm 0,19 bis 0,76. **Schluss: Eine allgemeine Faustregel trägt nicht.** R hängt am Teil und an V, ist aber je Teil glatt und steigt mit der Reduktion. Brauchbar wäre eine teilbezogene Schätzung aus zwei bis drei kurzen Läufen auf grobem Gitter (R bei zwei Reduktionen messen, dazwischen und darüber hinaus fortschreiben) statt einer festen Formel. Annahme: R hängt von der Voxelkante nur schwach ab (nicht geprüft). Die Rohdaten der Läufe liegen nicht im Repository.

**R in Abhängigkeit von der Voxelkante (19.11.2026), Läufe ohne Festigkeitsbedingung, 150 Iterationen:** R bei 60 % / 85 % Reduktion. **Winkel** (0,7 / 1,0 / 1,5 / 2,0 mm): 1,31 / 1,33 / 1,39 / 1,40 und 2,13 / 2,12 / 2,36 / 2,40 (±4 % bzw. ±6 %). **x_achse** (1,0 / 1,33 / 2,0 / 2,7 mm): 1,71 / 2,14 / 1,78 / 2,25 (±14 %) und bei 85 % 4,53 bis 5,65 (±11 %); bei 1,0 mm und 85 % zerfällt der Entwurf (lose Teile), kein Wert. **Test-1-Kragarm** (1,5 / 2,0 / 3,0 / 4,0 mm): 1,82 / 1,70 / 1,56 / 1,71 (±8 %) und bei 85 % 3,05 / 3,80 / 4,56 / 6,43 (R wächst mit der Kante, Faktor 2). Die Auslastung selbst fällt mit gröberer Kante (Winkel, voller Raum 0,105 bei 0,7 mm, 0,060 bei 2,0 mm). **Schluss:** R ist über die Kante deutlich stabiler als die Auslastung; für eine Schätzung auf grobem Gitter reichen ±15 %, bei dünnen Strukturen und hoher Reduktion (Kragarm 85 %) nicht. Der Entwurf der Schnellanalyse steht in `docs/schnellanalyse_entwurf.md` (Vorschlag, nichts gebaut). **Offen:** ob kurze Läufe (60 bis 80 Iterationen) dasselbe R liefern, und die Validierung der Vorhersage gegen die gemessene Haltegrenze.

**Spike Schnellanalyse (19.11.2026, `spikes/schnellanalyse/`).** (1) *Kurzläufe:* 60 Iterationen mit verkürzter Fortführung (p alle 4, beta alle 9) gegen 150 Iterationen, R auf grobem Gitter (Winkel 1,5 mm, x_achse 2,0 mm, Kragarm 3,0 mm) bei 60 / 85 %: Abweichung -0,9 / 0,0 %, +1,6 / +3,7 %, -4,0 / +11,0 %; 30 bis 50 s je Lauf. (2) *Vorhersage:* Kurzläufe bei 40, 70, 85 % auf grobem Gitter, R(V) logarithmisch-quadratisch durch drei Punkte; gegen die Referenz am normalen Gitter weicht R bei 60 und 75 % im Mittel um 10,4 % ab (Winkel +4,0 / +5,6, x_achse -20,3 / -21,1, Kragarm -6,0 / -5,4). In **Prozentpunkten Reduktion** an der Haltegrenze (R_krit 1,5 bis 4): mittlerer Betrag 5,4, größte 12,5 (x_achse); Winkel -1,5 bis -2,1, Kragarm +0,6 bis +4,2, x_achse +5,0 bis +12,5; in 9 von 11 Fällen zu optimistisch. **Schluss:** Machbar, drei Kurzläufe je Teil in rund 2,5 Minuten; die Ausgabe braucht eine Spanne (vorläufig Vorhersage -12 bis +2 Prozentpunkte). **Annahmen/offen:** drei Teile, elf Fälle; Kopfhalter (R konstant, keine Kurve) nicht behandelt; die Referenz der x_achse streut selbst über die Voxelkante um ±14 %. Entwurf in `docs/schnellanalyse_entwurf.md` aktualisiert.

**Schnellanalyse: Engine gebaut (19.11.2026).** `src/voxwerk/analyse/schnell.py` (Kurve R(V) logarithmisch-quadratisch durch zwei bis drei Stützpunkte, Anker (0 %, R = 1), keine Fortschreibung über den letzten Punkt, laufendes Maximum; Spanne -12 / +2 Prozentpunkte vorläufig; Sonderfälle voll_zu_hoch, flach, zerfall, mindestens) und `analyse/ablauf.py` (Kante des groben Gitters aus Volumen und Elementzahl 30.000, nie feiner als die des Nutzers; Kurzläufe 60 Iterationen, p alle 4, beta alle 9, bei 40 / 70 / 85 %, Abbruch bei überschrittener Grenze), Aufruf `voxwerk analysiere --sicherheit FAKTOR`, 41 Tests. **Korrektur am Entwurf:** F (Auslastung des vollen Raums) wird am **Gitter des Nutzers** bestimmt (eine Lösung), nicht am groben, weil Spannungsspitzen mit feinerem Gitter wachsen (Winkel 0,060 bei 2,0 mm, 0,105 bei 0,7 mm) und die Vorhersage sonst zu optimistisch wäre; bei zu wenig Speicher gilt das grobe Gitter mit Warnung. **Prüfung an den drei Teilen** (66 bis 94 s je Teil): Vorhersage / wahre Haltegrenze (interpoliert aus den Läufen am normalen Gitter, etwa ±2 Prozentpunkte) Winkel 85 / 80 %, x_achse 44 / 50 %, Kragarm 59 / 59 %. **Annahmen:** drei Teile, Sicherheitsfaktoren frei gewählt; das Netz für die Schwelle ohne CAD-Boolean (nicht gegen den Spike geprüft, die drei Werte oben sprechen dafür); Kopfhalter nicht geprüft.

**Schnellanalyse am Kopfhalter (19.11.2026):** `voxwerk analysiere` mit Sicherheitsfaktor 1: Voxelkante 3,39 mm, 91.770 Elemente, **264 s**; F = 0,4926 am Gitter des Nutzers (1,75 mm); R = 6,52 bei 40 % und 6,52 bei 70 % (Spike am normalen Gitter: 6,65). Urteil `flach`: schlanke Stelle bestimmt die Festigkeit, weniger Reduktion hilft nicht. Damit ist der Sonderfall an einem echten Lauf der Engine bestätigt. **Hinweis:** Die Zielelementzahl 30.000 gilt für das Volumen des Teils, das Gitter enthält die leeren Zonen; bei Teilen mit großem Leerraum liegt die Gitterzahl (und die Laufzeit) darüber.

**Schnellanalyse: Sicherheitsfaktor und Diagramm (19.11.2026, Entscheidung des Nutzers).** Voreinstellung 2 (`SICHERHEIT_STANDARD`), nicht unter 1; Anzeige als Linie: größte Reduktion je Sicherheitsfaktor (1 bis höchstens 10, bis zur Grenze 1/F des vollen Raums). Neu: `sicherheitsraster`, `haltegrenzen_je_sicherheit`, `analyse/diagramm.py`, `voxwerk analysiere --diagramm DATEI`, Tabelle der Faktoren 1 bis 5 in der Ausgabe. **Fehler gefunden und behoben:** Der vorzeitige Abbruch der Kurzläufe hing am gewählten Faktor; bei hohem Faktor fehlten dann die großen Reduktionen und die Linie war für kleine Faktoren falsch. Jetzt am Faktor 1 (Test). **Beobachtung:** Bei Teilen mit viel Reserve (Winkel, F = 0,088) ist die Linie bis Faktor 6 eine gestrichelte Untergrenze bei 85 % (höhere Reduktion wird nicht untersucht); das Diagramm sagt es.

**Schnellanalyse: Warnung vor dem Generieren (19.11.2026).** `ziel_warnung` (`analyse/schnell.py`), `analyse_schluessel` (`analyse/ablauf.py`), Signal `ergebnis_geaendert` im Dialog, `_merke_analyse` und `_frage_nach_analyse` im Fenster. Gewarnt wird nur, wo die Analyse etwas behauptet; bei `mindestens` nie. Eine Analyse zu einer geänderten Aufgabe zählt nicht. Tests: 8 für die Warnlogik, 3 für den Schlüssel, 5 für das Fenster. **Annahme:** der Schlüssel (Hash über `als_daten` ohne `ziel`) erkennt jede für die Analyse relevante Änderung; geprüft sind Voxelkante, Last und Ziel (gehört nicht dazu), nicht jede Eingabe einzeln.

**Schnellanalyse: Doppelter Sicherheitsfaktor gefunden und behoben (19.11.2026).** Beim Vorbereiten des Berichts fiel auf: Die Auslastung im Programm enthält schon den Sicherheitsfaktor des Werkstoffprofils (Voreinstellung 2,0; `versagensindex * profil.sicherheitsfaktor`). Die Schnellanalyse hat ihren Faktor zusätzlich aufgeschlagen, mit den Voreinstellungen also den Faktor 4. **Behoben:** F wird ohne den Werkstofffaktor geführt, der Faktor des Nutzers ersetzt ihn; `Analyseergebnis.sicherheit_werkstoff`, Hinweis im Dialog, in der Hilfe und in der Kommandozeile; 3 neue Tests. Bei Faktor gleich Profilwert gilt dasselbe Kriterium wie im Lauf. Die früheren Prüfwerte (Faktoren 6, 15, 30) entsprechen jetzt 3, 7,5 und 15; die Vorhersagen in Prozent Reduktion bleiben. **Folge für die Warnung vor dem Generieren:** Sie vergleicht das Ziel mit der Schätzung bei dem im Dialog gewählten Faktor; gilt der Faktor des Werkstoffs im Lauf, ist der Vergleich nur bei gleichem Wert vollständig vergleichbar (der Dialog sagt es).

**Schnellanalyse im Bericht (19.11.2026).** Neuer Abschnitt „Schnellanalyse (Schätzung vor dem Lauf)". Kommandozeile und Fenster schreiben die Analyse als `<name>.schnellanalyse.json` neben die Konfiguration (`analyse/speicher.py`; das Fenster `.oberflaeche.schnellanalyse.json`). `rechne_projekt` liest sie und nimmt sie nur, wenn ihr Schlüssel zur Aufgabe passt; sonst steht der Grund im Bericht (keine, andere Aufgabe, unlesbar); ein Lesefehler bricht den Lauf nicht ab. Der Abschnitt zeigt Sicherheitsfaktor, geschätzte Haltegrenze mit Spanne, Lage des Ziels, Stützpunkte, Grundlage und das Diagramm (als PNG-Daten-URI, der Bericht bleibt eine Datei). **Der Lauf prüft die Schätzung selbst** (`analyse/vergleich.py`): vorhergesagter Lastfaktor bei der Ziel-Reduktion (`1 / (R · F)`, `vorhergesagtes_r` mit Anker und ohne Fortschreibung) gegen den gemessenen (`1 / (Auslastung / Werkstofffaktor)`), mit Abweichung (positiv = Schätzung zu optimistisch). **Gemessen:** 30 Tests für Speicher, Vorhersage, Vergleich und Bericht, dazu 4 Läufe durch `rechne_projekt` am Quader. **Annahmen/offen:** der Vergleich gilt nur bei Ziel in Prozent (bei Gramm/Kilogramm entfällt er, weil die Reduktion dort erst nach der Voxelisierung feststeht); die Zahlen der Spanne (−12/+2 pp) bleiben [A], der Bericht sammelt nun bei jedem Lauf mit Analyse einen Messpunkt dazu (noch nicht ausgewertet).

### Nachtrag 19.11.2026: Festigkeitsbedingung aus der Schleife genommen

**Versuch** (Skript `spikes/schnellanalyse/q_versuch.py`; Test-1-Kragarm, 3 mm, 15.741 Elemente, 1.500 N, 150 Iterationen, b1n; Auslastung am binarisierten Ergebnis, Prüfung wie im Lauf): ohne gegen mit Bedingung (q = 0,5): **75 %** 0,630 gegen 0,637; **80 %** 0,808 gegen 0,790 (G endet bei 1,000); **82 %** 0,910 gegen 0,897; **85 %** 1,094 (V 0,150) gegen 1,035 (V 0,167, Ziel verfehlt, G 1,195). Spannungsexponent bei 75 %: q = 1,0 0,629, q = 2,0 0,614. Laufzeit 37 s ohne, 50 bis 63 s mit Bedingung. **Befund:** Gewinn 0 bis 5 Prozent, q ohne nennenswerte Wirkung (die Spannungsrelaxation rho^q mit q = 0,5 war schon der qp-Ansatz, kein neuer Weg). Zusammen mit den Messungen vom 18.11. (Kopfhalter: G springt mit p, Gradiententest stimmt) folgt: die Bedingung trägt bei scharfem Entwurf nicht.

**Geändert (Wunsch des Nutzers, 19.11.2026):** `projekt.FESTIGKEIT_IN_SCHLEIFE = False`; `rechne_projekt` rechnet einen Lauf ohne Bedingung statt des Laufs mit Bedingung samt möglichem zweiten Lauf (der "zwei Durchgänge", die den Kopfhalter auf über 100 Minuten brachten). Der Lauf mit Bedingung bleibt im Code (`optimize/ablauf.py`, Schalter wieder auf `True`). Die Festigkeit sichern Schnellanalyse, Nachweis am Ergebnis und Nachrechnung. 2 Tests in `tests/test_projekt.py`. Konzept Abschnitt 4 vermerkt die Änderung. **Revidiert:** Der Befund vom 15.10.2026 (Bedingung rettete einen Entwurf von 1,036 auf 0,966 bei 63,7 N, Quader 62 x 31 x 6) gilt für leichte Fälle weiter; er ist an diesem Teil nicht neu gemessen. **Annahmen/offen:** gemessen an einem Teil (Kragarm) bei einer Kante und einer Last; Kopfhalter aus den Messungen vom 18.11.; ob die Nachrechnung ohne Bedingung die Festigkeit zuverlässig herstellt, zeigt erst der Lauf am Kopfhalter (nicht gerechnet).

**Kopfhalter, ganzer Lauf ohne Bedingung in der Schleife (19.11.2026)** (85 % Reduktion, 1,75 mm, 599.950 Elemente, ohne Nachweis, Original und Nachrechnung): **33,3 Minuten** für 150 Iterationen in einem Lauf (6 bis 15 s je Iteration) gegen 6.040 s (101 Minuten, zwei Läufe) mit Bedingung am 18.11. Das Ergebnis ist dasselbe wie der abgelieferte zweite Lauf damals: Festigkeit am binarisierten Ergebnis 3,290, 472 dünne Stellen (0,19 % der Fläche), Urteil beanstandet (9 lose Teile im Netz, 4 Brückenstellen). Das Ziel wird getroffen (Masse -0,00 %). **Gefunden und behoben:** Die Meldung "Lauf verworfen, rechne ohne Festigkeitsbedingung neu" erschien auch ohne verworfenen Lauf; sie steht jetzt nur noch mit `FESTIGKEIT_IN_SCHLEIFE`; 1 Test. **Offen:** Das Teil hält bei 85 % nicht (Auslastung 3,29 schon ab 40 %, eine Druckstrebe); ob die Nachrechnung die Festigkeit herstellen kann, ist nicht gemessen (drei weitere Läufe zu je rund 35 Minuten, vermutlich ohne Erfolg).

**Schnellanalyse, Legende unter dem Diagramm (19.11.2026, Nutzer am Gerät).** Der Dialog lief auf dem echten Gerät ("funktioniert ganz gut und sieht gut aus"); die Legende lag im Fall mit gestrichelter Untergrenze über der Linie. Jetzt steht sie unter der Zeichenfläche (`baue_figur` in `analyse/diagramm.py`, drei Spalten), 2 Tests (Legende unter der Zeichenfläche und innerhalb der Figur), beide Fälle gerendert und angesehen. Damit ist die Prüfung am Gerät für Schrift und Layout des Dialogs bestätigt.

**Schnellanalyse an zwei neuen Teilen (19.11.2026): Fontblock und U-Halter (beide `bambu_abs`, Lasten des Nutzers, sehr gering belastet).** Schnellanalyse (grobes Gitter 2,01 mm / 3,50 mm, 208 s / 360 s): R bei 40 / 70 / 85 % Reduktion **Fontblock 1,22 / 1,97 / 5,81**, **U-Halter 0,97 / 0,88 / 1,26**; Schätzung beider Teile bei Faktor 1 bis 5 "mindestens 85 %" (die Grenze liegt über dem untersuchten Bereich, die Spanne ist damit nicht prüfbar). **Referenzläufe** (150 Iterationen, ohne Bedingung in der Schleife, Fontblock 1,25 mm = 144.648 Elemente, U-Halter 2,5 mm = 184.008 Elemente, 8 bis 14 Minuten je Lauf), R = Auslastung des binarisierten Ergebnisses durch die des vollen Raums:

| Teil | Reduktion | R vorhergesagt | R gemessen | Abweichung |
|---|---|---|---|---|
| Fontblock | 60 % | 1,50 | 1,82 | −17,6 % |
| Fontblock | 80 % | 3,45 | 3,22 | +7,0 % |
| U-Halter | 60 % | 1,00 | 0,94 | +6,1 % |
| U-Halter | 80 % | 1,03 | 0,93 | +9,9 % |

Mittlerer Betrag 10,2 % (vorher an drei Teilen 10,4 %), größte 17,6 %: **gleiche Größenordnung wie an den ersten drei Teilen.** **Grenze in Prozentpunkten (nur Fontblock, R_krit 2,0 / 2,5 / 3,0):** vorhergesagt 70,4 / 75,2 / 78,2 %, Referenz (linear zwischen 60 und 80 %) 62,6 / 69,7 / 76,9 %, Differenz +7,8 / +5,5 / +1,3 Prozentpunkte, alle zu optimistisch und **innerhalb der Spanne von −12/+2**. **U-Halter:** R bleibt im ganzen Bereich bei etwa 0,93 bis 0,94 (die Auslastung des Ergebnisses liegt unter der des vollen Raums, wegen der Spitze an der Lasteinleitung im vollen Raum); die Vorhersage trifft das (1,00 und 1,03), die Kurve ist praktisch flach, die Grenze nicht erreichbar. **Annahmen/offen:** nur zwei Referenzpunkte je Teil, die Referenz zwischen ihnen linear angesetzt; die Grenze in Prozentpunkten ist nur an einem Teil prüfbar; die Last beider Teile ist so gering, dass keine Haltegrenze im Bereich liegt (R ändert sich mit der Last nicht, deshalb sind weitere Läufe mit größerer Kraft nicht nötig). Die Spanne bleibt unverändert −12/+2; sie beruht jetzt auf vier Teilen, davon drei mit Grenze im Bereich. Konfigurationen und Logs liegen nicht im Repository.

**Nachrechnung folgt dem Schalter (19.11.2026).** Beim Kopfhalter (85 %, mit Nachrechnung) lief der Prozess über vier Stunden ohne Ergebnis: `rechne_projekt` rief `baue_laeufer` mit der Voreinstellung `mit_festigkeit=True`. Die Nachrechnung rechnete also bis zu dreimal 150 Iterationen **mit** der Bedingung, die im Hauptlauf seit dem Commit `0830c69` aus ist. **Behoben:** `mit_festigkeit=FESTIGKEIT_IN_SCHLEIFE`; 1 Test (Last 50.000 N löst die Nachrechnung am Quader aus, geprüft wird der Parameter). Volle Suite 4925 bestanden, 1 übersprungen. **Offen:** Der Kopfhalter-Lauf mit Nachrechnung ohne Bedingung läuft neu (Log sichtbar); das Ergebnis steht noch aus.

**Kopfhalter mit Nachrechnung ohne Bedingung (19.11.2026)** (85 %, 1,75 mm, 599.950 Elemente, ohne Nachweis und Original; Commit `275c9ed`): erster Durchgang 37,0 Minuten, Auslastung 3,290 (überschritten, voller Raum 0,493); Nachrechnung mit Warmstart: **67,8 % Reduktion 3,280, 31,1 % 3,278, 15,6 % 3,278, alle überschritten**; gesamt 89,5 Minuten (die Nachrechnung rund 52 Minuten, vorher über vier Stunden ohne Ende). **Befund:** Die Auslastung bleibt bei allen Reduktionen bei 3,28; selbst bei 15,6 % Reduktion (fast alles Material) hält der Warmstart vom scharfen Entwurf die Stelle bei 3,278, obwohl der volle Raum 0,493 hat. Das Muster passt zu den Messungen vom 18.11. (Empfindlichkeit fällt bei scharfem Entwurf, Spitze am selben Element) und gilt jetzt auch für die Nachrechnung: **Sie kann den Entwurf nicht entlasten, weil der Warmstart bei p = 3 und hoher Schärfe neues Material neben der Stelle nicht mehr bekommt.** Der Grund im Bericht ("zu hoch belastet mit diesem Werkstoff und dieser Lagerung") stimmt hier nicht: der volle Raum hält. **Offen, nicht untersucht:** (a) Ort und Geometrie der Spitze (Element (45, 87, 60), Mindestdicke 5,25 mm gegen 1,8 mm verlangt), ob eine Kante oder Ecke im Entwurfsraum sie erzeugt; (b) Nachrechnung ohne Warmstart (frischer Lauf je Reduktion; bei 40 % gemessen ebenfalls 3,28, also vermutlich gleich); (c) der Grund-Text.

**Kopfhalter: Ursache der Auslastung 3,3 gefunden, der Überhangfilter (20.11.2026).** Vorbefund (Ergebnis des 85-%-Laufs mit Nachrechnung, Spannungsbild): Die Spitze (von Mises 95,6 MPa gegen 0,7 MPa im vollen Raum) liegt am Element (45, 87, 60), am Rand einer dünnen Schale in den obersten Schichten (z = 60 bis 63); der Querschnitt bei y = 87 hat im Ergebnis 297 mm² gegen 3.819 mm² im Entwurfsraum und ist bei 85 % und 40 % Reduktion **identisch** (297,06 mm²), also unabhängig vom Volumen. **Versuch** (3 mm, 129.129 Elemente, 40 % Reduktion, 150 Iterationen, ohne Bedingung, 4 bis 4,5 Minuten je Lauf): A normal **2,370**; B ohne Überhangfilter (`support_aktiv` und `bruecke_aktiv` aus) **0,319**; C ohne Mindestdicke **2,370** (bitgleich zu A); D ohne beides **0,319**; voller Entwurfsraum 0,314. **Befund:** Der Überhangfilter (45°, Brücke 10 mm, Druckrichtung z) erzwingt die dünne Schale; die Mindestdicke spielt keine Rolle. Ohne Überhangfilter hält das Teil, die Auslastung liegt dann beim vollen Raum. Der Kopfhalter ist also **kein Fehler der Festigkeitsbedingung oder der Nachrechnung**, sondern eine Folge der Bauteillage: In dieser Lage lässt sich mit dem Überhangfilter keine tragende Struktur aufbauen, die hält, und weniger Reduktion hilft nicht (3,28 bei 15,6 %). Das erklärt auch, warum die Festigkeitsbedingung und der Warmstart nichts änderten. **Folgerungen, nicht umgesetzt:** (1) Der Bericht sagt bei so einem Ergebnis "zu hoch belastet mit diesem Werkstoff und dieser Lagerung", das stimmt nicht; richtig wäre "mit dieser Bauteillage und den Überhangvorgaben". (2) Die Schnellanalyse zeigt den Fall nur als "schlanke Stelle" (R konstant); sie kennt die Ursache nicht. (3) Andere Bauteillage oder Support ausprobieren (Meilenstein Bauteilausrichtung, `docs/v2.md` Abschnitt 10). **Annahmen/offen:** an einem Teil und einem Gitter (3 mm) gemessen, nicht am 1,75-mm-Gitter des früheren Laufs; die genaue Wirkung des Filters (warum gerade diese Schale) ist nicht aufgeschlüsselt; ob eine andere Lage hält, ist nicht gemessen.
### Kopfhalter: Vergleich von Brückenfilter und Drucklage (20.11.2026)

Vier Vergleichswerte bei 3 mm Voxelkante, 40 % Zielreduktion und 150 Iterationen.
Materialprofil, Lasten und Lager entsprechen dem Lauf aus `e34c67a`.
Die Auslastung stammt aus der Prüfung am binarisierten Voxelmodell.

| Variante | Auslastung | Befund am STL |
|---|---:|---|
| Flach, beide Filter (Referenz) | 2,370 | Festigkeit überschritten |
| Flach, nur Brückenfilter abgeschaltet | 3,887 | undicht, 63 beanstandete Brückenstellen |
| Seitenlage (CAD-Bettebene y = −22,5 mm, Druckrichtung +y), beide Filter | 0,422 | dicht, eine einseitig ungestützte Spanne von 38,92 mm bei 1,50 mm Druckhöhe, zwei Stellen unter 1,8 mm |
| Flach, mit Stützstrukturen geplant, beide Filter abgeschaltet (Referenz) | 0,319 | dicht, 14 Stellen unter 1,8 mm, Brückenprüfung nicht angefordert |

Der Einzelvergleich zeigt, dass das Deaktivieren des Brückenfilters allein die
Auslastung in der flachen Lage verschlechtert. Die Seitenlage verbessert sie
deutlich. Bei der Vorprüfung der fünf achsparallelen Alternativen war sie die
einzige Lage ohne gemeldete schwebende Schutzzone. Die Netzprüfung fand dort
dennoch eine ungestützte Spanne. Deshalb ging die flache Variante mit
vorgesehenen Stützstrukturen in den Feinlauf.

**Feinlauf (1,75 mm, 40 % Zielreduktion).** Flach, Brücken- und Überhangfilter
aus, Mindestdicke aktiv. 150 Iterationen, b1n ab Iteration 50. Das STL wiegt
812,4 g. Auslastung im binarisierten Voxelmodell: 0,496, im vollen Entwurfsraum:
0,493. Der Standardnachweis am fertigen Netz ergibt **0,8742** (+76,1 % gegenüber
dem ungerundeten Voxelwert 0,4965). Die Nachgiebigkeit steigt von 456,3 auf
495,7 N·mm (+8,63 %). 903.088 Tetraeder, 3.874.197 Freiheitsgrade, CG mit AMG
(130 Iterationen, Restresiduum 1,0·10⁻⁸). Der Netznachweis dauerte 2.065 s
(34,4 min). Die beobachtete Spitze des physischen Prozessspeichers betrug
16,8 GiB, gegenüber 11,8 GB als Schätzung der Spitze des gesamten Laufs.
Festigkeitsprüfung und Netznachweis bestanden mit angesetzten Materialwerten.
Gesamturteil **beanstandet** wegen sechs Stellen unter 1,8 mm. Zwei weitere
dünne Stellen in geschützten Zonen zählen nicht als Mangel. Stützstrukturen
sind für diese Variante im Slicer einzuplanen.

Konfigurationen, Protokolle und Berichte:
`ergebnisse/kopfhalter_druckvergleich_2026-11-20/`.

**Laufoption „Stützen nur bei Bedarf“.** Überhang- oder
Festigkeitsbeanstandungen lösen bei gewählter Option einen zweiten Lauf mit
erlaubten Stützen bei gleichem Ziel und in derselben Drucklage aus. Der
Bericht vergleicht beide Varianten. Geprüft über die Kommandozeile mit
einem kleinen realen Lauf und anhand der gespeicherten Kopfhalter-Messdaten
bei 1,75 mm und 40 % Zielreduktion: Die Ablaufsteuerung wählt den Entwurf
mit Stützen, zeigt den bestandenen Netznachweis und meldet die sechs zu
dünnen Stellen weiter als Beanstandung (Rückgabewert 2). Für diesen
Ablauftest wurden die beiden Kopfhalter-Rechnungen wiederverwendet.

**Drei Stützmodi (20.11.2026).** Die Auswahl im Druckerbereich und
`--stuetzmodus` ersetzen den automatischen Zweitlauf. `ohne` erzwingt
den bisherigen Überhangfilter, `minimieren` erlaubt Stützen und gewichtet
einen differenzierbaren Stützkennwert in der Optimierung, `unbeschraenkt`
rechnet ohne Überhang- und Brückenfilter. Die zulässigen Winkel und
Brückenlängen gehen in die Bewertung des mittleren Entwurfs ein. Der Bericht
zeigt Stützstellen am fertigen Netz. Alte Konfigurationen behalten die
Wirkung der bestehenden Haken. Das Gewicht 1,0 ist eine Voreinstellung [A],
untersucht an zwei Bauteilen; es ist über `experte.stuetzgewicht` änderbar.

**Abnahme Kontrollstab.** Der stützfreie Referenzlauf und `minimieren` mit
Gewicht 1,0 bestanden alle verlangten Prüfungen; kein gemeldeter Stützbedarf
und keine zu dünnen Stellen. Massen 11,229 und 11,230 g. Der Gradiententest
gegen zentrale Differenzen erreichte einen relativen Fehler von höchstens
1,8·10⁻⁹ an den untersuchten Richtungen mit Zonen und Lastflächen, vor und
nach b1n.

**Abnahme Kopfhalter.** Bei 1,75 mm und 40 % Zielreduktion ergab
`minimieren` Gewicht 1,0 eine Voxel-Auslastung 0,501, 5.642 mm²
ungestützte Fläche und 4 gemeldete Stützstellen. Die Referenz ohne Filter
hatte 12.204 mm² und 8 Stellen bei denselben Bewertungsgrenzen. Die
Mindestdickenprüfung beanstandete 167 Stellen gegenüber 6 in der Referenz;
die Variante ist damit beanstandet. Der Netznachweis des ursprünglichen STL
scheiterte an vier Kanten. Ein separater Neuaufbau des CAD-Booleans mit
0,0001 mm Versatz ergab ein geschlossenes Ersatznetz. Dessen separater
Netznachweis ergab eine Auslastung von 0,8588 und eine Nachgiebigkeit von
514,1 N·mm (926.284 Tetraeder, 3.943.938 Freiheitsgrade, 141 CG-Schritte,
Restresiduum 9,1·10⁻⁹, 2.189 s). Das ist eine Gegenprobe am Ersatznetz;
das ursprüngliche Laufergebnis bleibt wegen des fehlgeschlagenen Nachweises
unvollständig. Die vollständige Testsuite bestand mit 4.944 bestandenen und
einem übersprungenen Test. Messergebnisse und Protokolle liegen unter
`ergebnisse/druckmodi_abnahme_2026-11-20/`.

**Kopfhalter: Hautprüfung und Mindestdicke (20.11.2026).** Das ursprüngliche
STL war nach dem Zusammenführen der Ecken topologisch geschlossen, enthielt
aber fünf degenerierte Dreiecke. Nach der Bereinigung der Sliver im Netzleser
blieben vier offene Kanten. `ist_dicht_nach_stl` prüft nun dieselbe bereinigte
Haut. Nach den bisherigen diagonalen Wiederholungen probiert der Boolean
zusätzlich die sechs Achsrichtungen mit 0,1 µm Versatz. Am gespeicherten
Kopfhalter-Entwurf entstand damit ein geschlossenes, vom Netzleser
akzeptiertes STL. 61 gezielte Tests bestanden; Ruff und Formatprüfung sauber.

Die Mindestdickenmessung an demselben Ergebnis fand vor dem CAD-Boolean
170 Stellen und nach dem Boolean 167; beim neu erzeugten Netz 165. Die
dünnen Bereiche sind damit überwiegend bereits vor dem CAD-Boolean vorhanden.
Ein Neuaufbau aus dem gespeicherten Dichtefeld ergab ohne Glättung 202,
mit fünf Glättungsschritten 138 Stellen. Das sind weiterhin Beanstandungen;
bei den Neuaufbauten wurde die Volumenschwelle neu bestimmt, sodass die
Zahlen keinen isolierten Glättungsvergleich darstellen. Die eingestellte
1,75-mm-Voxelkante löst nach der Drittelregel 5,25 mm statt der geforderten
1,8 mm auf. Ob ein feineres Gitter die Stellen beseitigt, ist noch nicht
gemessen.

Der vollständige Wiederholungslauf mit dem korrigierten Boolean liegt in
`ergebnisse/druckmodi_abnahme_2026-11-20/kopfhalter_175_boolean_korrigiert/`.
Die Optimierung wurde mit unveränderten Einstellungen neu gerechnet. Der
reguläre Netznachweis lief durch: Auslastung 0,8521 am Netz gegen 0,5007
im Voxelmodell (+70,17 %), 943.291 Tetraeder, 4.023.642 Freiheitsgrade,
152 CG-Schritte, Restresiduum 8,9·10⁻⁹ und 3.018 s Nachweisdauer.
Das STL wiegt 818,009 g und die Festigkeitsprüfung ist bestanden.
**Gesamturteil beanstandet:** 165 Stellen unter 1,8 mm. Vier Stellen
benötigen Stützen. Materialwerte sind angesetzt und die
Netz-Auswertevorschrift ist nicht geeicht.

**Stützmodi-Vergleich an drei Bauteilen (20.11.2026).** Je 150 Iterationen für x-Achse, Wandwinkel und die neu definierte Wippe in den Modi ohne, minimieren und unbeschränkt; der Kopfhalter blieb außen vor. Alle neun Läufe endeten mit Urteil „beanstandet“, jeweils mindestens wegen Mindestdicke. Eine einheitliche nachträgliche Überhang-/Brückenprüfung fand für die drei Modi an der x-Achse 0/0/0, am Wandwinkel 10/0/10 und an der Wippe 3/3/15 kritische Stellen. Das sind keine Slicer-Supportmengen. Wandwinkel und Wippe wurden aus Speichergründen mit 1,75 bzw. 1,0 mm Voxelgröße gerechnet, was die 1,8-mm-Mindestdicke unzureichend auflöst. Die x-Achsenkräfte sind Testannahmen. Beim Wandwinkel bestanden alle Varianten aus mehreren Netzteilen; bei der Wippe war dies im Modus ohne der Fall. Die Nachgiebigkeiten von Voxel- und Netzmodell weichen bei Wandwinkel und Wippe um rund 99,8–100 % ab; Ursache offen und Festigkeitswerte daher nicht als belastbaren Nachweis behandeln. Die Wippe hat zudem in der gewählten Drucklage schwebende Schutzzonen. Einzelheiten, Eingabekopien und Protokolle: `ergebnisse/stuetzmodi_vergleich_2026-11-20/vergleich.md`.
**Nachgiebigkeitsabweichung Wippe/Wandwinkel untersucht (21.11.2026).** In allen sechs gespeicherten Fällen greifen einzelne Voxel-Lastknoten an keinem tragenden Materialelement an: Wippe 7/22/14 von 2592, Wandwinkel 2/9/2 von 3685 (jeweils ohne/minimieren/unbeschränkt). Die lokale Energiebilanz allein dieser Knoten im Ersatzmaterial mit E_min = 1e-9 liefert eine unabhängig berechnete Untergrenze von mindestens 99,1 % der protokollierten Voxel-Nachgiebigkeit. Die Überprüfung der Rundungsintervalle der protokollierten Schwellen änderte die Untergrenzen nicht. Die Netzrechnung wählt Lastflächen neu an den tatsächlichen Randfacetten; daher ist das kein reiner Vergleich gleicher Lastdiskretisierung. Messskript und Zahlen: `ergebnisse/stuetzmodi_vergleich_2026-11-20/nachgiebigkeit_audit.py` und `nachgiebigkeit_audit.json`. Die Zusammenhangsprüfung lässt Lastknoten ohne Material bisher durch; eine geeignete Behandlung fehlender Lastflächen und die Erhaltung von Gesamtkraft und Moment sind vor einer Korrektur zu klären. Es wurde kein FEM-Code geändert. Der Befund gibt weder die Festigkeit noch die getrennten Netze frei.
**Unabhängige FEM-Gegenprüfung (21.11.2026).** Die sechs Fälle der Nachgiebigkeitsabweichung wurden erneut geprüft: eigene H8-Gaußintegration und matrixfreier Löser reproduzieren die ursprünglichen lokalen Untergrenzen; die Auswertung wurde wiederholt und lieferte identische Ergebnisse. Eine vollständige Kondensation des von den betroffenen Lastknoten erreichten Ersatzmaterialgebiets ergibt 99,8445 bis 99,9915 % der im HTML-Bericht ausgewiesenen Voxel-Nachgiebigkeit. Das größte relative Residuum lag unter 5e-12. Bei der Wippe verbleiben rechnerisch 2,54 bis 2,68 Nmm, am Wandwinkel 151,8 bis 176,2 Nmm. Diese Restgröße ist eine Schur-Komplement-Arbeit unter äquivalenter Last, keine validierte korrigierte Bauteilrechnung; die Netzgeometrie und die Lastverteilung unterscheiden sich. Auch die gerundeten Schwellenwerte wurden geprüft. Skript und Messwerte: `ergebnisse/stuetzmodi_vergleich_2026-11-20/fem_gegenprobe.py` und `fem_gegenprobe.json`. Eine Behandlung der fehlenden Lastanbindung wurde nicht implementiert; Festigkeits- und Druckfreigabe bleiben offen.
**Lastanbindung im binarisierten Voxelmodell (21.11.2026).** Vor der Festigkeitsprüfung und dem Voxel-Spannungsbild wird jeder Lastfall auf belastete Knoten ohne angrenzendes Material sowie auf Lasten an losen Teilen geprüft. Fehlt die Anbindung, bricht die Voxelprüfung mit Lastfall und Knotenzahl ab; die Kräfte werden nicht still umverteilt. Der Projektlauf dokumentiert die nicht ausführbare Prüfung; der Netznachweis kann separat weiterlaufen. Die Schnellanalyse meldet diesen Fehler mit der betroffenen Reduktion, statt ihn als zerfallenen Entwurf auszuwerten. Frühere Schnellanalyse-Dateien der Version 1 werden wegen fehlender Prüfung abgelehnt und müssen neu berechnet werden. Die sechs gespeicherten Wippen- und Wandwinkelfälle melden die unabhängig gemessenen 7/22/14 beziehungsweise 2/9/2 betroffenen Knoten; ein tragender Vergleichsfall, Kräftepaar und dichteabhängige Volumenlast sind getestet. Vollständige Suite: 4.952 bestanden, 1 übersprungen; Ruff und Formatprüfung sauber. Eine kraft- und momentenerhaltende Neuverteilung teilweise fehlender Lastflächen ist nicht implementiert; die Festigkeit der beanstandeten Ergebnisse bleibt offen.
**Umlegung unangebundener Knotenlasten (21.11.2026).** `verteile_unangebundene_lasten` (`strength/zusammenhang.py`) legt Lastknoten ohne Material auf tragende Knoten in 3 Elementkanten Reichweite um; Kraft und Moment bleiben exakt erhalten (Test auf 1e-10). Eingehängt in `pruefe_festigkeit` (Meldung im Feld `umverteilte_lastknoten`) und Spannungsbild. Ohne Ziel in Reichweite oder bei nicht darstellbarem Moment bleibt der Fehler. Drei bestehende Tests mussten angepasst werden, weil ihre Last jetzt erfolgreich umgelegt wird (Lagen weiter weg gesetzt; Schnellanalyse-Test erwartet den Fehler nun bei 60 % statt 30 %). **Nicht gemessen:** die sechs Wippen-/Wandwinkelfälle wurden mit der Umlegung noch nicht neu geprüft, die Festigkeit bleibt offen; Reichweite und Gewichtung sind Annahmen [A].

**Umlegung an den sechs Fällen gemessen (21.11.2026).** Skript `ergebnisse/stuetzmodi_vergleich_2026-11-20/umlegung_pruefung.py`, Zahlen in `umlegung_pruefung.json`. Die Umlegung legte 7/22/14 (Wippe) und 2/9/2 (Wandwinkel) Lastknoten um; Kraft und Moment blieben auf 1e-13 N bzw. 1e-10 N·mm erhalten, die größte Knotenkraft stieg um 10 bis 57 %. Gefunden und behoben: Die Umlegung legte Kraft auf gestützte Freiheitsgrade (Aufgabe lehnt das ab); Ziele sind nun nur freie Freiheitsgrade (Test `TestLager`). **Voxel-Nachgiebigkeit gegen Netz (N·mm), vorher Abweichung etwa 99,8 bis 100 %:** Wippe ohne/minimieren/unbeschränkt 2,677/2,639/2,544 gegen 2,621/2,591/2,471 (+2,1/+1,8/+3,0 %); Wandwinkel 176,2/151,8/152,0 gegen 186,7/156,9/156,4 (−5,6/−3,3/−2,8 %). Damit ist die Ursache der alten Abweichung bestätigt und die Umlegung stimmt mit dem Netz im Rahmen weniger Prozent. Auslastung im Voxelmodell: Wippe 0,072/0,045/0,043, Wandwinkel 0,160/0,129/0,144. **Annahmen:** Diese Auslastungen sind weit unter 1, aber die Wippenlast ist nur eine Testannahme und die Netz-Auswertevorschrift ist nicht geeicht; als Festigkeitsfreigabe gelten sie nicht. Die beanstandete Mindestdicke und die schwebenden Schutzzonen der Wippe bleiben unberührt.

**Durchsicht nach der Lastumlegung (21.11.2026).** *Analyse.* Gemessen: Erhaltung von Kraft und Moment (Tests und sechs Fälle), Übereinstimmung der Voxel-Nachgiebigkeit mit dem Netz auf −5,6 bis +3,0 %. Angenommen und vorgemerkt [A]: Reichweite 3 Elementkanten, Gewicht `1 + (d/h)^2`, die Umlegung ändere die Spannung nur dort, wo ohnehin nicht bewertet wird (Lasteinleitungszone); nur an den Nachgiebigkeiten gemessen, nicht an den Spannungen. Frühere Befunde: Die Aussage „Festigkeit der sechs Fälle bleibt offen“ gilt nur noch für die Freigabe, nicht mehr für die Voxelrechnung; der Satz „Schnellanalyse meldet den Fehler“ gilt nur noch, wenn die Umlegung scheitert. *Aufräumen:* nichts Totes entstanden; die Herleitung steht nur in `verteile_unangebundene_lasten` und im Konzept. *Optimierung:* keine; die Umlegung läuft nur, wenn Lastknoten ohne Material vorkommen, und kostet dann einen KD-Baum und ein 6-Zeilen-Ausgleichsproblem, eine Messung dazu fehlt und ist bei Sekundenbruchteilen nicht begründet. *Richtigkeit:* vollständige Suite 4.964 Tests, 0 Fehler, 1 übersprungen; Ruff und Format sauber; bei der Durchsicht gegen die Aufgabe fiel der Lagerfehler (gestützte Freiheitsgrade) auf, den kein Test vorausgedacht hatte, jetzt behoben. Offen: Spannungsvergleich Voxel gegen Netz an der Lasteinleitung.

**Spannungsvergleich Voxel gegen Netz an den sechs Fällen (21.11.2026).** Skript `ergebnisse/stuetzmodi_vergleich_2026-11-20/spannungsvergleich.py`, Zahlen in `spannungsvergleich.json`. Von Mises je Voxelelement, Netzwerte der Tetraeder je Element gemittelt (alle Tetraeder zugeordnet), Voxelmodell mit Lastumlegung, Material mittlere Stufe. **Außerhalb der Lasteinleitungszone** liegen die Perzentile eng beieinander: Median 0,46/0,45 MPa (Wippe ohne, Voxel/Netz), p95 0,59/0,63, p99 0,72/0,82; Wandwinkel ohne Median 1,46/1,45, p95 1,94/1,92, p99 2,34/2,36. Die übrigen Fälle verhalten sich gleich (p99 Abweichung höchstens −13 % bis +4 %). Die Höchstwerte weichen stärker ab (Netz 1,1 bis 2,9 gegen Voxel 0,8 bis 1,2 an der Wippe, Wandwinkel 5,2 bis 5,6 gegen 3,2 bis 3,5): einzelne Netzspitzen, die das gröbere Voxelgitter glättet. **In der Zone** liegt das Voxelmodell unter dem Netz: Wandwinkel p99 3,7 bis 4,1 gegen 4,4 bis 5,4 (−15 bis −25 %), Höchstwert 7,8 bis 8,3 gegen 10,1 bis 11,6; Wippe p99 0,70 bis 0,79 gegen 0,62 bis 0,69 (+0 bis +14 %). Die Zone wird nicht bewertet, die Umlegung unterschätzt dort also die Spitze am Wandwinkel. Bestätigt ist: Außerhalb der Einleitung rechnet die Voxelprüfung mit der Umlegung wie das Netz; die Festigkeit der sechs Fälle hängt an den Netzspitzen und an der ungeeichten Auswertevorschrift, nicht an der Lastanbindung. Schwellen und Materialstufe sind angesetzt.

**Wippe bei 0,6 mm: Mindestdicke bei aufgelöster Drucklage (21.11.2026).** Kopie der Wippen-Eingabe, nur `voxelgroesse_mm: 0,6`, Stützmodus minimieren, 74 % Reduktion, ohne Netznachweis und ohne Original-Spannung (Ordner `ergebnisse/stuetzmodi_vergleich_2026-11-20/wippe_06mm_minimieren`, nicht versioniert). 1.179.068 Elemente, 3,65 Mio. Freiheitsgrade, 150 Iterationen (Grenze), 45,2 min, 13,0 GB Optimierung (die Speichersperre lehnte den ersten Start bei 10 GB frei ab; zweiter Start nach Freigabe von Speicher). Nun löst das Gitter 1,8 mm auf (d_rechnen = d_druck), trotzdem: **271 Stellen unter 1,8 mm** (0,83 % der geschnittenen Fläche, 120 Schichten) gegen 332 bei 1,0 mm; Gesamturteil beanstandet. Die feinere Auflösung beseitigt die Stellen also **nicht**, sie senkt die Zahl nur um etwa 18 %. Voxel-Auslastung 0,049, Gewicht 30,8 g (Ziel 29,5). b1n wurde nicht eingeschaltet: Im erodierten Entwurf hing die Last an keinem Lager. Offen: ob die dünnen Stellen am Mindestdurchmesser-Filter (3 Voxel breit, Warnung des Programms) oder an der Prüfung liegen; das Programm warnt selbst, dass unter 4 Voxeln Breite einzelne Streben knapp ausfallen (4 Voxel wären 0,45 mm).

**Wippe: schwebende Schutzzonen, Lage geprüft (21.11.2026).** `voxwerk pruefe --lage` für beide Lagen der Wippe (`flach` und `richtung4`, das ist dieselbe Ebene mit umgekehrter Normale): In beiden schweben dieselben drei Zonen mit denselben Zahlen (lager1_zone 210 von 1.560, kraft1_zone1 210 von 1.560, kraft1_zone2 180 von 1.500 Elementen bei 1,0 mm). `ausrichtung` bewertet beide Lagen gleich (Stützbedarf 5,1 %, Bett 3.825 mm²). Die schwebenden Anteile sind die oberen Hälften waagrecht liegender Bohrungszonen: ein Überhang, den keine der beiden Lagen vermeidet. Eine Lage mit senkrechter Bohrungsachse wurde nicht angelegt und nicht gerechnet. Ergebnis: nichts zu reparieren, es sind Stützen oder eine andere Lage nötig (Entscheidung des Nutzers).

**CalculiX gegen Programm-FE an der Wippe (21.11.2026).** Skript `ergebnisse/stuetzmodi_vergleich_2026-11-20/calculix_wippe.py` (nutzt die Hilfen aus `spikes/archiv/calculix_referenz.py`), Zahlen in `calculix_wippe.json`. Netze: die gespeicherten Nachweisnetze der drei Wippenläufe (54.723 bis 62.917 Tetraeder, P2 mit 281.000 bis 324.000 Freiheitsgraden), CalculiX 2.23 C3D10 mit denselben Lagern und Lasten (konsistente Knotenkräfte des Programms). **Ergebnis: Auf demselben Netz stimmen beide überein.** Verschiebung relativ 6e-8 bis 9e-8, Spannung je Komponente 4e-8 bis 9e-8, Nachgiebigkeit 2,62130/2,59084/2,47106 N·mm (Programm gleich CalculiX auf 8 Stellen), geglättete Auslastung 0,17004/0,06381/0,05211, identisch mit den im Lauf berichteten Netz-Auslastungen. Zeit: Programm (SuperLU) 60 bis 117 s, CalculiX 15 bis 19 s. Das bestätigt den Löser und die Spannungsberechnung an einem echten Bauteil, nicht nur am Testteil vom 02.11. **Nicht bestätigt:** die Auswertevorschrift (Glättung mit R = h, Zone 3h): sie ist in beiden Rechnungen dieselbe Funktion und wird von CalculiX nicht geprüft. Ungeglättet liegt die Auslastung höher (roh 0,197 gegen 0,170 geglättet, ohne Stütze); welcher Wert dem wirklichen Bauteil näher liegt, sagt nur ein Versuch am Probekörper. Ebenfalls offen: die Netzfeinheit (die Netze sind die des Nachweises, keine Konvergenzreihe an der Wippe) und die angesetzten Werkstoffwerte.

**Kopfhalter: woher die +70 % Auslastung kommen (21.11.2026).** Skript `ergebnisse/druckmodi_abnahme_2026-11-20/kopfhalter_spannungsvergleich.py`, Zahlen in `kopfhalter_spannungsvergleich.json`; gespeichertes Voxelbild (`spannungsbild.npz`) gegen das Netz (`spannung_netz.npz`, 943.291 Tetraeder, alle einem Voxelelement zugeordnet), Von Mises in MPa, Element = 1,75 mm. **Das Spannungsfeld stimmt im Ganzen überein:** außerhalb Lasteinleitung und Schutzzonen Median Voxel 0,873 gegen Netz (Mittel je Element) 0,899 (+3 %), p95 1,74 gegen 1,84 (+6 %), p99 2,64 gegen 2,91 (+10 %). **Die Abweichung steckt in den Spitzen:** Höchstwert 14,5 (Voxel) gegen 16,4 (Netzmittel je Element) und 21,0 (höchster einzelner Tetraeder); in den Elementen der zehn höchsten Netzwerte liegt das Voxelbild bei 7,0 bis 14,5 gegen 18,6 bis 21,0 (Faktor 1,3 bis 2,8, bei 5 bis 12 Tetraedern je Element). Die höchsten Netzspitzen sitzen bei (1,2 | 74,7 | 10,6) und (74,8 | 74,8 | 11,0) außerhalb der Zonen, also im Bauteil an Stellen mit Querschnittsübergang (z = 10 bis 11 mm), sowie an der Unterseite in den Zonen. Der Spannungshöchstwert verhält sich 21,0/14,5 = 1,44; die Auslastung (0,852 gegen 0,501) um 1,70. Da die Auslastung eine überwiegend quadratische Funktion der Spannung ist, passt ein Spannungsverhältnis um 1,3 bis 1,4 an der maßgebenden Stelle rechnerisch zu +70 % (1,3² = 1,69); das ist eine Plausibilität, **keine Zerlegung** der Auslastung nach Mode. **Gemessen:** Verteilung und Lage der Spitzen. **Nicht gemessen:** welche Mode (Xc, Zt, Schub) an der Netzspitze maßgebend ist und ob die Spitze am Netz (Splitter, q < 0,1) oder an der Geometrie (der CAD-Boolean setzt scharfe Kanten) entsteht, und die Auslastung mit der gleichen Glättung am Voxelbild. Die Voxelspitzen sind durch das 1,75-mm-Gitter geglättet; die Abweichung ist damit überwiegend eine Auflösungsfrage an wenigen Stellen, nicht ein Fehler des Voxelmodells im Ganzen.

**GUI-Überarbeitung, erste Etappe (21.11.2026).** Auftrag des Nutzers: Erscheinungsbild und Aufräumen, 3D-Ansicht im NX-Stil dunkelgrau. Neu `ui/qt/stil.py` (alle Farben an einer Stelle, Palette, Stylesheet, Verlaufshintergrund der Ansicht), angewandt in `starte`. Weg: die doppelten Knöpfe Übernehmen, Prüfansicht, Hilfe, Schließen unten links (sie stehen in Leiste und Menü); geblieben sind Generieren (Hauptknopf, orange) und Schnellanalyse. Feste Grautöne in acht Dialogen durch die Rolle `hinweis`, `warnung`, `fehler` im Stylesheet ersetzt. Warnfeld als Kasten. Ansichtsauswahl passt ihre Breite an. Geprüft per Bildschirmfoto: Entwurfsraum (Fontblock), Ergebnis und Spannung optimiert (Wippe). **Nicht geprüft:** die einzelnen Dialoge (Material, Einstellungen, Lasten, Markieren, Analyse) und die Prüfansicht auf dem dunklen Grund sowie die Darstellung unter hellem Windows. Die UI-Tests (692) laufen grün; die vollständige Suite ist nicht neu gelaufen. Offen aus dem Auftrag: Zonenkörper durchsichtig, Beschriftung am Körper, Messwerkzeug (Roadmap Abschnitt 7 Punkt 5).

**GUI-Überarbeitung, zweite Etappe (21.11.2026).** Auf Wunsch des Nutzers: linke Spalte scrollt nur hoch und runter (Rollbereich, Breite so, dass nichts abgeschnitten wird), Mausrad über Schiebern, Zahlenfeldern und Auswahllisten scrollt statt Werte zu ändern (`RadSchutz`, Test `test_ui_radschutz.py`, ohne den Schutz schlagen die Tests fehl), Pfeiltasten der Zahlenfelder entfernt (Stylesheet, gilt auch in den Dialogen), Kraftpfeile kleiner (0,12 statt 0,18 der Bauteilkante, 0,08 bei mehreren Stellen) und je markierter Stelle ein Pfeil (Entwurf: je Auswahl; Aufgabe und Ergebnis: Lastknoten nach Nähe gruppiert, `GRUPPENABSTAND` 2,5 Voxelkanten [A]). Dialoge durchgesehen (Material, Einstellungen, Lasten, Analyse, Läufe): einheitlich dunkel; der Materialdialog war 1.202 Pixel hoch und scrollt jetzt (Höhe höchstens 90 % des Bildschirms). **Neu:** Haken „Beschriftung“ (Namen der Lager, Kräfte und Bereiche am Körper, bleibt beim Wechsel der Ansicht) und „Messen“ (das Messwerkzeug von pyvista, zwei Punkte anklicken). Ein Test fand einen Fehler: pyvista legt die Beschriftung unter `beschriftung-labels` an, das Ausschalten hätte sie stehen lassen (behoben). Die durchsichtigen Zonenkörper aus der Roadmap sind im Entwurf schon gebaut (`_zeichne_zonen`). **Nicht geprüft:** das Messwerkzeug mit echter Maus (nur Ein- und Ausschalten im Test), die Prüfansicht (HTML), die Darstellung auf einem anderen Bildschirm. Das Farbschema gilt unabhängig von der Windows-Einstellung, hell und dunkel sind damit gleich; getestet nur unter dunklem Windows. Gerechnet: 854 gezielte UI-, Szenen- und Materialtests grün; die vollständige Suite steht aus.

**Messen am Bauteil (21.11.2026).** Auf Wunsch des Nutzers ersetzt ein eigenes Werkzeug (`ui/messen.py`, ohne Qt, `tests/test_messen.py`) das pyvista-Messwerkzeug. Schrift weiß auf dunklem Kasten in fester Bildschirmgröße (blieb vorher beim Zoomen nicht gleich und war schwarz). Zwei Arten: **Merkmal** (Fläche: Inhalt und Kantenmaße; Kante: Länge, bei geschlossener Kreiskante Durchmesser; Bohrung und Zapfen: Durchmesser und Tiefe) und **Abstand** (zwei Punkte). Zwei Merkmale nacheinander angeklickt: bei zwei runden Merkmalen **zwei Werte**, Abstand der Mitten (zwischen den Achsen, ein axialer Versatz zählt nicht) und kleinster Abstand von Kante zu Kante (Mitten minus beide Radien; bei axial getrennten Bohrungen mit dem axialen Spalt); zwei parallele Flächen geben ihren Abstand. Kanten sind die Ketten von Netzkanten zwischen demselben Flächenpaar (CAD-Flächen bei STEP, sonst Knickwinkel). Am Fontblock gemessen: Bohrung Ø 5,00 mm, Tiefe 10,00 mm, zwei Bohrungen Mitten 30,00 mm, Kante zu Kante 25,00 mm. **Annahmen [A]:** Die Kantentoleranz beim Klick (1,2 % der Bauteildiagonale) ist nicht an Bedienung gemessen; bei Netzen aus STL ist der Durchmesser aus einem Polygonnetz gerechnet (am Zylinder mit 64 Seiten auf 1 % genau getestet). Merkmale messen nur am Bauteil (Entwurfsraum, Original), im Ergebnis gilt nur Abstand. Nicht geprüft: Bedienung mit echter Maus.

**Messen, Texte gekürzt (21.11.2026).** Auf Wunsch des Nutzers kurze Beschriftungen: Abstand `l = …`, zwei Bohrungen `d1 = …` (Abstand der Mitten) und `d2 = …` (kleinster Abstand von Kante zu Kante), Bohrung `Ø …, t = …`, Zapfen `Ø …, l = …`, Fläche `A = …`, Kante `l = …`, Kreiskante `Ø …`. Die Erklärung von d1 und d2 steht beim Messen in der Statuszeile. Tests angepasst.

**Messen, ein Knopf (21.11.2026).** Auf Wunsch des Nutzers: ein Werkzeug statt zwei, als Knopf `Messen` in der Leiste (Gruppe MESSEN, wie Lager und Kraft, schließt das Markieren aus); oben rechts bleibt nur der Haken `Beschriftung`. Ein Klick misst das Merkmal unter dem Zeiger (Fläche A, Kante l, Bohrung oder Zapfen d und l, zwei Merkmale l1 für den Abstand der Mitten und l2 für Kante zu Kante), mit Strg setzt man freie Punkte (zwei Punkte ergeben l). Bezeichnungen: Abstand und Länge `l`, Durchmesser `d`, Fläche `A`.

**Messen ohne Punkt zu Punkt (21.11.2026).** Auf Wunsch des Nutzers entfällt das Messen zwischen freien Punkten (Strg-Klick) vorerst; übrig bleibt das Messen von Merkmalen mit einem Knopf. `messe_abstand` bleibt im Modul als Rückfall für zwei Merkmale ohne gemeinsame Regel. **Fehler gefunden und behoben:** Die Messfunktion benutzte den Attributnamen `_messpunkte`, den die Kalibrierung der Rechenzeit schon hatte; Umschalten des Messens oder ein Ansichtswechsel hätte die Kalibrierpunkte geleert (im Stand `a271bcf` und davor). Regressionstest `test_messen_laesst_die_kalibrierpunkte_in_ruhe` schlägt gegen die alte Fassung fehl.

**Einstellungen des Nutzers von Tests entkoppelt (21.11.2026).** Anlass: Der Nutzer meldete, die Steuerung (Drehen, Verschieben) sei „wieder umgestellt“. Gefunden: Tests und Hilfsskripte öffneten ein `Hauptfenster` mit der **echten** Ablage der Einstellungen (Registry), und zwei Tests (`test_sprache`, `test_ui_einheiten_fenster`) schrieben dort Werte und stellten sie mit eigenem Sichern und Zurückschreiben wieder her. Die Liste der zuletzt geöffneten Dateien enthielt Beispieldateien aus Tests. Der genaue Auslöser der gemeldeten Umstellung ließ sich nicht belegen (die gespeicherte Belegung entspricht der Vorgabe vom 16.11.: Mausrad drücken dreht, rechte Taste verschiebt). **Behoben:** `ui/qt/ablage.py` (`oeffne_ablage`, Umleitung über `VOXWERK_EINSTELLUNGEN`), im Fenster benutzt; `tests/conftest.py` leitet die Ablage für **jeden** Test in eine eigene INI-Datei um; Test `test_qt_einstellungen_isoliert.py`. Beim Bau schrieb ein Diagnose-Lauf mit der ersten, unwirksamen Fassung zweimal den Wert `nur_im_test` in `maus/mitte_druck` der echten Registry; beide Male auf `drehen` zurückgesetzt und danach nachgemessen, dass die Tests die Registry nicht mehr ändern.

**Kleine Reste, Auswahllisten in der Sprache (22.11.2026).** Der Übersetzer setzte Knöpfe, Beschriftungen und Menüs um, aber keine Einträge von Auswahllisten; im englischen Fenster blieben `Anisotrop (FDM-3D-Druck)`, `(aus dem Projekt)`, `(aus der Datei)`, `Entwurfsraum`, die Stützmodi und `(alle)` deutsch. Neu: `bausteine.uebersetzter_eintrag` legt den deutschen Urtext am Eintrag ab (Rolle `URTEXT`), `Uebersetzer` setzt ihn beim Sprachwechsel um (auch zurück auf Deutsch); Profilnamen des Nutzers ohne Urtext bleiben unangetastet. Die **Ansichtsauswahl** hörte auf den sichtbaren Text (`currentTextChanged`, `findText`); sie hört jetzt auf die Kennung in den Daten, sonst wäre das Umschalten im englischen Fenster ausgefallen. Tests `test_ui_combo_sprache.py` (6; zwei davon schlugen vor der Änderung fehl); 931 UI-, Szenen- und Sprachtests grün. **Nicht gemacht (offen):** Modusfrage beim neuen Projekt, Wortwahl „gedruckt“, Mindestgröße nur in XY im isotropen Modus; der Offset steht schon in der gewählten Einheit (Lastendialog).

**Kleine Reste, Modusfrage beim neuen Projekt (22.11.2026).** „Neu aus 3D-Modell“ fragt nach der Einheit (nur STL) jetzt auch den Modus: *Wie wird das Bauteil hergestellt?* mit den beiden Einträgen des Modusfelds (anisotrop FDM oder isotrop); Abbrechen legt nichts an. Vorher begann jedes neue Projekt als FDM, der Wechsel ging nur über das Modusfeld (`docs`, Isotroper Modus Stufe 3, „Nicht gemacht“). Tests `test_ui_neu_modus.py` (4; drei schlugen vorher fehl), die fünf Test-Dateien mit ersetzter Einheitenfrage angepasst (die Ersatzfunktion gibt jetzt je nach Frage die Einheit oder den ersten Eintrag zurück). 975 UI-, Szenen- und Sprachtests grün. Englischer Text ergänzt. **Nicht von Hand angeklickt.**

**Kleine Reste, Wortwahl „gedruckt“ (22.11.2026).** Die Texte, die auch im isotropen Modus erscheinen können, sagen jetzt „fertig“ oder „gefertigt“ statt „gedruckt“: Meldung bei nicht erreichter Auswahl (`projekt.py`), die Meldungen und die Erklärung der Konstante im Netznachweis (`validation/am_netz.py`), zwei Sätze im Bericht und die Prüfansicht (mit englischer Fassung im Katalog). **Bewusst nicht geändert:** Stellen, die nur im FDM-Modus vorkommen (Material- und Druckvorgaben, Bettfläche, Brücken, Überhangfilter); dort ist „gedruckt“ richtig. 486 gezielte Tests grün.

**Isotroper Modus: Dichtefilter gemessen, bleibt als Numerik (22.11.2026).** Der Nutzer wollte im isotropen Modus alle Filter und Mindestgrößen weg. Gebaut (`af21fd0`): keine Dichtefilter-Stufe, keine Radien, keine Texte. **Gemessen** am Beispiel `isotrop_kragarm` (78 x 15 x 40 Elemente, 2 mm, 80 Iterationen, ohne Nachweis; Ordner `ergebnisse/isotrop_filter_vergleich`, nicht versioniert): *mit Filter* ein Zusammenhangsgebiet, 0 % feste Elemente ohne Nachbar, Nachgiebigkeit 0,1275, Urteil bestanden; *ohne Filter* ein deutliches **Schachbrettmuster im Schnitt** und feine Voxelsäulen am Bauteil, 1,7 % feste Elemente ohne Nachbar, der Anteil dünner Stellen (ein Voxel dick) steigt von 0,50 auf 0,72, das **fertige Netz besteht aus 36 losen Teilen** (Urteil beanstandet), die Nachgiebigkeit sinkt auf 0,0988 (–22 %), was nur der bekannte Schein des Schachbretts ist. Danach auf Wunsch des Nutzers der Filter zurück, **unsichtbar**: Er bleibt als reine Numerik in der Kette (Radius aus der Voxelkante, in allen Achsen gleich, 3 Voxelkanten), ohne Einstellung und ohne Anzeige. **Entfallen bleiben** im isotropen Modus alle Texte: Filterradius in Konsole, Bericht und Prüfansicht, der Abschnitt „Fertigung und Filter“ der Prüfansicht, die Hinweise zur Rechenuntergrenze und Mindestdicke. **Nachgeprüft:** Der Lauf mit dem zurückgebauten Code liefert ein **bit-gleiches Dichtefeld** wie der alte Lauf mit Filter, die Konsole nennt keinen Filterradius, Urteil bestanden. Tests `test_isotrop_ohne_filter.py` (7) und `test_isotrop_stufe1.py` angepasst; Konzept ergänzt (Isotroper Modus). Der veraltete Roadmap-Punkt „Mindestgröße nur in XY im isotropen Modus“ ist damit erledigt: Dort galt seit dem 15.11. R_z = R_xy.

**Discord- und Spendenknopf (22.11.2026).** Auf Wunsch des Nutzers vor der Veröffentlichung. Die Adressen stehen an einer Stelle, `ressourcen.LINKS`; der Discord-Link ist ein dauerhafter Einladungslink. Neuer Knopf `Discord` in der Leiste (Gruppe PROGRAMM, gezeichnetes Symbol, öffnet den Link im Browser über `QDesktopServices`, nur `https://`-Adressen aus der Tabelle). Der **Spendenknopf erscheint erst, wenn ein Eintrag `spenden` in `LINKS` steht** (PayPal.me oder Ko-fi vom Konto des Kleinunternehmens); bis dahin gibt es keinen Knopf, damit kein Platzhalter ohne Ziel entsteht. **Offen:** der Spendenlink des Nutzers. Tests `test_ui_gemeinschaft.py` (6); 840 gezielte UI-, Leisten-, Sprach- und Lizenztests grün. Der Link wurde nicht aufgerufen, nur die Öffnung im Test abgefangen.

**Spendenknopf eingetragen (22.11.2026).** `ressourcen.LINKS['spenden']` zeigt auf die Ko-fi-Seite des Nutzers; der Knopf `Spenden` (Herz) steht neben `Discord` in der Gruppe PROGRAMM. Ko-fi antwortet auf automatische Abfragen mit einer Bot-Prüfung (HTTP 403), die Erreichbarkeit der Seite wurde deshalb **nicht von hier geprüft**, nur die Öffnung im Test abgefangen. Tests `test_ui_gemeinschaft.py` (10).

**Ordner umbenannt, Umgebung nachgezogen, `datamap` erst bei Bedarf (22.11.2026).** *Umbenennung:* Der Ordner heißt `Voxwerk` (vorher `strukturoptimierer`). Die editierbare Installation der Umgebung `so` zeigte noch auf den alten Pfad und wurde mit `pip install --no-deps -e .` neu gesetzt; vier Spikes (`beschleunigung/aufbau.py`, `beschleunigung/spike_gitterfolge.py`, `halten_lauf.py`, `schnellanalyse/q_versuch.py`) und `netzvergleich-spike/SKILL.md` hatten feste Pfade. Tests laufen nur in `so` (das globale Python 3.12 hat weder `pyamg` noch `pyvistaqt`, dort scheiterten 190 Tests an fehlenden Modulen). *Speicher:* Messung am Kragarm (Produktpfad mit Festigkeit, eine Auswertung): Spitze 7,5 / 6,5 / 6,3 GB je Million Elemente bei 1,0 / 0,8 / 0,65 mm, die Zeit je Auswertung wächst stärker als linear (13 / 15 / 22 s je Million). Der Begrenzer (11 GB je Million, gemessen bis 9,1 am vollen Lauf) bleibt unverändert. Spitze je Aufbauschritt bei 0,8 mm: `Muster.__init__` der Grobstufen +1,58 GB, feines Nichtnullmuster +1,0 GB über dem Dauerwert, Auswertung 1 treibt die globale Spitze (`elementenergie`). *Aenderung:* `Nichtnullmuster.datamap` entsteht erst beim ersten Zugriff (`datamap_sofort=False` im Operator); der CSR-Zusammenbau, die Nachrechnung und das Kalibrieren bauen sie dann einmal. In der Schleife wird sie mit Numba nie gebraucht (3 Auswertungen: 0 CSR-Aufrufe, gezählt). **Gemessen** (`winkel_test` 0,6 mm, 253.368 Elemente, je zwei Läufe vorher und nachher): Aufbau 7,4 → 3,9 s, Dauerwert 1,32 bis 1,37 → 1,00 GB, Spitze 2,00 → 1,35 GB, Zeit je Auswertung unverändert (4,8 gegen 4,7 s); Kragarm 1 mm: 10,3 → 4,1 s, 2,39 → 1,73 GB, 4,6 gegen 4,6 s. Bitgleich (`tests/test_datamap_spaet.py`, 12 Tests); `python -m pytest` 5063 bestanden, 1 übersprungen. *[A]:* nur Aufbau und drei Auswertungen gemessen, kein voller Lauf mit Entwurfskette; ohne Numba nimmt die Schleife den CSR-Weg und baut `datamap` wie vorher; die Fehlermeldungen zur Form der Zuordnung kommen im Operator erst beim ersten CSR-Zusammenbau (die Zuordnung kommt aus pyMOTO, nicht vom Nutzer). *Verworfen:* S15 (kompakte Nummerierung) lohnt hier nicht: Die große Matrix enthält die leeren Bereiche seit S4 schon nicht mehr (`winkel_test`: 39,5 % tote Freiheitsgrade, 79,5 Nichtnullen je lebendem Freiheitsgrad); eingespart würden nur etwa 0,1 bis 0,15 GB der groben Stufen [A]. *Offen:* Zwischenfelder der Auswertung (`elementenergie`, +0,34 GB) und `Muster.__init__` der Grobstufen (S9, nur noch dieser Rest) sowie der Nachweis am Netz mit 10,5 GB als Untergrenze für Rechner mit 16 GB.

**d/3 gegen d/4, gemessen (22.11.2026).** Die Empfehlung d/4 (4 Voxel je Mindestdurchmesser) ist umgesetzt; die beiden „Offen“-Einträge vom 14.11. oben waren überholt und sind als erledigt markiert (Anlass: Ich hatte sie vor dem Prüfen des Codes als offen gemeldet). Zweiter Datenpunkt für die Annahme [A] im Konzept (bisher ein Lauf, `x achse test`): `examples/winkel_test.yaml` (d = 3 mm), nur `voxelgroesse_mm` verändert, je 150 Iterationen mit Nachweis am Netz, ohne Spannung am Original (`--kein-original`). **Gemessen:** 1,0 mm (d/3, 57.288 Elemente) 2,2 min Optimierung, 203 s gesamt; 0,75 mm (d/4, 133.168) 5,1 min, 395 s; 0,6 mm (d/5, 253.368) 10,7 min, 764 s (Faktor je Schritt rund 2,3 und 2,1 gegen die Elementzahl 2,3 und 1,9). Nachgiebigkeit des binarisierten Ergebnisses im Voxelmodell gegen das Netz: +11,9 / +8,3 / +2,7 % (das Voxelmodell ist zu steif); die Netznachgiebigkeit der fertigen Teile liegt bei 5,33 / 5,11 / 5,31 N·mm, die Ergebnisse sind also gleich gut. Auslastung Voxel → Netz: 0,107 → 0,116, 0,118 → 0,131, 0,129 → 0,160; sie wird mit feinerem Gitter **nicht** besser abgeglichen (Kerbspitzen wachsen am Netz), alle Werte liegen weit unter 1,0. Mindestdicke am Netz: in allen drei Läufen bestanden, der Effekt aus `core/problem.py` (0,45 gegen 0,01 % zu dünn) zeigte sich hier nicht. *[A]:* ein Bauteil, ein Lastfall, je ein Lauf; die Entwürfe unterscheiden sich zwischen den Läufen (lokale Optima), das Verhältnis Voxel zu Netz je Entwurf ist davon unabhängig, der Vergleich der Netzwerte untereinander nicht. Läufe liegen im Scratchpad (`d34`), nicht im Repository. Das Konzept ist nicht geändert; ein Satz zu dieser Messung bei der Annahme [A] zur Mindestgröße (Abschnitt „Grenzen und offene Punkte“) bleibt ein Vorschlag an den Nutzer.

### Durchsicht nach M8 (22.11.2026)

**1. Analyse.** *Gemessen:* Alle Punkte des Konzepts zur Oberfläche (Abschnitt „Oberfläche (zuletzt, M8)“) sind im Code vorhanden; geprüft durch Suche im Code und Lesen der Stellen, **nicht** durch Bedienen des Fensters: Voxelschieber bis 2,0 mm (`VOXEL_MAX_MM`, `fenster.py:278`) mit Rechenzeit über „Kalibrieren“ (`ui/qt/kalibrieren.py`, von `fenster.py:116` genutzt), Gewichtsreduktion 5 bis 95 % (`ui/eingabe.py`), Ausgangs- und Zielmasse, Prüfansicht (`ui/pruefansicht.py`), Ergebnisansicht mit STL-Export, Einheiten mm/in, N/lbf, MPa/psi, g/kg/lb (`ui/einheiten.py`), Sicherheitsfaktor über die Profildatei. Die Empfehlung d/4 ist umgesetzt (`EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER = 4`). *Angenommen und offen:* (a) **Die Abnahme von M8 fehlt weiter.** Das Konzept nennt für die Oberfläche kein messbares Kriterium (anders als M0 bis M7); mein Vorschlag vom 19.10. steht unverändert: zwei Teile vollständig durch das Fenster, jede Eingabe nur dort erzeugt, beide Läufe bis zum Bericht. Entschieden ist das nicht; ohne diese Entscheidung bleibt M8 formal offen. (b) Technik „PySide6 und pyvistaqt [A]“ im Konzept: in Gebrauch, die Annahme ist durch den Betrieb gedeckt, aber nicht als Test auf anderen Rechnern geprüft. (c) Windows 11 Home ist die einzige geprüfte Umgebung. *Frühere Befunde, die nicht mehr unbesehen gelten:* die „Offen“-Einträge zu d/3 und d/4 (14.11.), im Text als erledigt markiert (Eintrag „d/3 gegen d/4, gemessen“ oben); die Speicherschätzung aus `speichergrenze.py` galt vor dem späten `datamap` (Eintrag „Ordner umbenannt, Umgebung nachgezogen, `datamap` erst bei Bedarf“): die Koeffizienten (11 GB je Million Elemente) wurden nach der Änderung **nicht** neu gemessen und liegen dadurch eher zu hoch [A].
**2. Aufräumen.** Gesucht mit einem Wegwerfskript (Namenssuche über src, tests, spikes, scripts): keine Definition auf Modulebene (1.415) und kein Modul ist ohne Nennung. Das ist ein **schwaches** Verfahren (zählt Nennungen, auch in Kommentaren; erkennt keinen Code, der nur von toten Funktionen gerufen wird); ein richtiges Werkzeug (z. B. vulture) wäre eine neue Abhängigkeit und braucht Rückfrage. Nicht gelöscht, aber vorgemerkt: (a) die Herleitung zu Gl. 13 steht in `robust.py` und im Spike `mindestgroesse_vorschlag.py` (Eintrag vom 21.11., Umstellung oder Löschen steht aus); (b) `examples/ergebnis/pruefansicht.html` und `verlauf.jsonl` sind getrackt, obwohl `ergebnis/` in `.gitignore` steht (Laufergebnisse, wechseln bei jedem Lauf); Vorschlag: `git rm --cached`, Entscheidung beim Nutzer; (c) in den Spikes stehen Beispielpfade mit dem Benutzernamen (im Veröffentlichungsordner ersetzt, im Arbeitsordner unverändert). Überholte Abschnitte: die beiden „Offen“-Einträge zu d/4 sind bereinigt.
**3. Optimierung.** In dieser Durchsicht keine neue. Die gemessene Optimierung dieser Sitzung steht im Eintrag „`datamap` erst bei Bedarf“: `winkel_test` 0,6 mm Aufbau 7,4 -> 3,9 s, Spitze 2,00 -> 1,35 GB; Kragarm 1 mm Aufbau 10,3 -> 4,1 s, Spitze 2,39 -> 1,73 GB; Zeit je Auswertung unverändert.
**4. Richtigkeit.** `python -m pytest` (Umgebung `so`): **5063 bestanden, 1 übersprungen**, 0 Fehler (Lauf auf `a25a6da`; danach nur Dokumente geändert, `git diff a25a6da HEAD -- src tests` leer). `ruff check src tests spikes` und `ruff format --check src tests spikes`: sauber (458 Dateien). **Übersprungen:** Der eine Test ist sehr wahrscheinlich in `tests/test_pardiso_nachweis.py` (`pypardiso` fehlt in `so`; nicht einzeln bestätigt). Die PARDISO-Umgebung (`...\Temp\so_pardiso_venv`) existiert nicht mehr, deshalb sind die Tests und Wege mit PARDISO in dieser Sitzung **nicht** gelaufen [A]; der letzte Lauf damit steht in den früheren Einträgen. Optionale Pakete: `numba`, `OCP`, `trimesh`, `pymoto`, `pyamg`, `pyvistaqt`, `PySide6` sind in `so` vorhanden, `pypardiso` fehlt. *Durchsicht gegen das Konzept:* kein Widerspruch gefunden; das Konzept ist nicht geändert. *Nicht geprüft:* Bedienung des Fensters im Betrieb (nur Code gelesen), mehrere Bildschirme oder andere Skalierungen, Rechner mit weniger als 24 GB.

### Nachtrag zur Durchsicht nach M8 (23.11.2026)

Vorgemerkte Punkte (a) und (b) erledigt. (a) `spikes/mindestgroesse_vorschlag.py` ruft jetzt `voxwerk.optimize.robust.schranke_dilatiert` statt Gl. 13 selbst zu rechnen; die Formel steht nur noch in `robust.py`. Gleiche Zahl (`ziel * v_dil / v_int`), zusätzlich die Eingabeprüfung des Produkts. Geprüft: ruff sauber, beide Spikes importierbar, `tests/test_mindestgroesse_b1n.py` 67 bestanden. Die Spikes selbst wurden **nicht** neu gelaufen. (b) `examples/ergebnis/pruefansicht.html` und `verlauf.jsonl` aus der Versionierung genommen (`d761d64`). Abnahme M8: Prüfliste in `docs/abnahme_m8.md`, Durchlauf am Fenster steht aus (vom Nutzer verschoben).

### Speicher nach `datamap`: Vollläufe und Rest von S9 (23.11.2026)

**Speicherschätzung (`speichergrenze.py`) neu geprüft.** Kurzmessung Kragarm (Funktionale bauen, drei Auswertungen, Skript `speicher_skalierung.py` im Scratchpad): 1,0 mm 318.087 Elemente 1,73 GB (5,4 je Mio.), 0,8 mm 623.424 Elemente 2,95 GB (4,7), 0,65 mm 1.132.092 Elemente 5,08 GB (4,5); vor `datamap` bei 0,65 mm 7,17 GB: **-29 %**. Das ist **nicht** vergleichbar mit den 9,1 GB je Million vom 18.11. (150 Iterationen). Vollläufe `winkel_test` (150 Iterationen, Nachweis am Netz, Spitze des Prozesses, Abtastung alle 50 ms): 1,0 mm (57.288 Elemente) 1,61 GB, 0,75 mm (133.168) 1,66 GB, 0,6 mm (253.368) 2,33 GB, also höchstens 9,2 GB je Million (Nachweis und Optimierung nicht getrennt; bei den kleinen Gittern bestimmt der Nachweis die Spitze). **Ergebnis:** Die Koeffizienten bleiben (11 GB je Million, Nachweis 10,5 GB); die Messungen widerlegen sie nicht, belegen aber auch nicht, dass sie zu hoch sind [A]. Die frühere Vermutung "eher zu hoch" ist damit nur für die Auswertung allein belegt, nicht für den ganzen Lauf.

**Rest von S9.** Spitze je Aufbauschritt (`spitze_je_schritt.py`, Kragarm 0,65 mm, Gesamtspitze 5,09 GB): `Muster.__init__` der Grobstufen +2,93 GB kurzzeitig (4 Aufrufe, 7,2 s), `FEOperator.__init__` +1,73 (bleibt großteils), `galerkin_grobmatrizen` +1,43; die Gesamtspitze selbst liegt aber in `FEOperator.elementenergie` (4,47 -> 5,08 GB, +0,62). Würde `Muster.__init__` die Grobstufen ohne Zwischenfelder bauen (Teilstücke je Elementblock), sänke die Spitze auf die der Auswertung (5,08), also um höchstens 0,25 GB (5 %). **Nicht gebaut:** Gewinn zu klein für einen Umbau mit Risiko in der Zuordnung `platz`. Der Dauerwert (rund 3,8 GB) ist von der Auswertung bestimmt, nicht vom Aufbau.

### Nachweis-Speicher je Tetraeder (23.11.2026)

Messung `x_achse_test` mit 0,7 mm Voxelkante (ca. 348.000 Elemente, 150 Iterationen, Nachweis am Netz, `--kein-original`; Skript `phase_spitze.py` im Scratchpad, RSS alle 50 ms): Nachweis **76.632 Tetraeder, 347.079 Freiheitsgrade, 189,8 s, CG mit AMG 92 Iterationen**; Prozessspitze in der Nachweisphase **2,87 GB**, in der Optimierung davor 2,86 GB (beide gleich hoch, die Phasen sind damit nicht sauber getrennt). Rückgabewert 2 (Lauf fertig, am Bauteil zu beanstanden: Auslastung am Netz 0,183 gegen 0,073 im Voxelmodell); das ist ein Ergebnis, kein Fehler. Die Zeile "Nachweis am fertigen Netz" erschien zweimal (zweiter Durchgang nicht ausgewertet). **Je Tetraeder:** 2,87 GB / 76.632 = 37 kB; aus den Messungen vom 18.11.: Kragarm 5,29 GB / 150.890 = 35 kB, Kopfhalter 9,14 GB / 271.763 = 34 kB. Der Nachweis wächst also etwa mit der Tetraederzahl (34 bis 37 kB je Tetraeder, drei Bauteile, enthält den bleibenden Anteil des Prozesses [A]). Die feste Annahme `NACHWEIS_GB` = 10,5 entspricht damit rund 300.000 Tetraedern; Teile mit weniger Tetraedern (die Regel, nicht die Ausnahme) werden zu vorsichtig eingeschätzt, Teile mit mehr zu knapp. **Nicht geändert.** Vorschlag, wenn der Nutzer will: die Schätzung aus der Tetraederzahl rechnen, die vor dem Lauf nicht bekannt ist (hängt am Teil und an der Netzkante des Nachweises); eine Näherung aus Oberfläche oder Volumen des Bauteils wäre erst zu messen. Für 16-GB-Rechner heißt das: Der Nachweis am Kopfhalter (9,14 GB) passt knapp, größere Teile nicht; einen Hebel im Nachweis selbst habe ich nicht gesucht.

### Tetraederzahl und Nachweis-Speicher: Vorhersage aus Volumen und Kante (23.11.2026)

**Gemessen (Wegwerfskripte `tet_fit.py`, `phase_spitze.py` im Scratchpad).** (a) Aus 20 vorhandenen Ergebnisordnern (`bericht.html` für die Tetraederzahl, `ergebnis.stl` für das Volumen V, `konfiguration.yaml` für die Voxelkante): **Tetraeder ≈ 10 bis 11 × V / k³** mit k = max(Voxelkante, `NACHWEIS_MINDESTKANTE_MM` = 2 mm). Wandwinkel (V 153.000 mm³, k 2 mm): 10,1 bis 10,2; Kopfhalter (V 719.000 mm³, k 2 mm): 10,0 bis 10,4; `x_achse` 10,5 bis 11,0; dünne oder kleine Teile streuen von 9 bis 17 (wippe 15 bis 17, Kontrollteil 9 bis 14). (b) Nachweis-Speicher am **Wandwinkel (1,75 mm, 193.481 Tetraeder, 891.705 Freiheitsgrade, 571 s, CG mit AMG 271 Iterationen): Spitze 6,61 GB = 34,2 kB je Tetraeder**; Optimierung davor 2,25 GB. Mit den drei früheren Punkten (37, 35, 34 kB je Tetraeder bei 77.000 bis 272.000 Tetraedern) **wächst der Nachweis-Speicher bei vier Bauteilen linear mit der Tetraederzahl, 34 bis 37 kB je Tetraeder** (bleibender Prozessanteil eingeschlossen).

**Folgerung (nicht geändert).** Der feste Ansatz `NACHWEIS_GB` = 10,5 gilt nur für rund 300.000 Tetraeder. Der Kopfhalter bei 1,75 mm Voxelkante hat laut seinem Bericht 903.088 Tetraeder (Voxelkante unter 2 mm ändert die Netzkante nicht mehr); linear fortgeschrieben wären das **rund 31 GB**, ein Faktor drei über dem Ansatz. Das ist **extrapoliert**: größter gemessener Punkt ist 272.000 Tetraeder, der 903.000-Fall liegt beim 3,3-fachen. Der Lauf `03_fein_mit_nachweis` wurde auf einem Rechner mit 24 GB gerechnet; wie viel Speicher er brauchte, ist nicht festgehalten. Die Schätzung `speichergrenze.py` würde ihn als "passt" melden, wo der Nachweis tatsächlich auslagert (Zeit statt Speicher). **Vorschlag, Entscheidung beim Nutzer:** `NACHWEIS_GB` aus V, Voxelkante und 34 bis 37 kB je Tetraeder rechnen (V der Entwurfsraum mal (1 - Reduktion) als Näherung, Faktor 10,5, obere Streuung 17). Nicht gebaut, weil es die Planung ändert und der Faktor an vier bis fünf Teilen hängt [A]; vorher ein Test an einem Teil mit 500.000 Tetraedern wäre sinnvoll (dauert rund eine Stunde, braucht rund 17 GB und damit fast den ganzen Speicher).

### Eingabeprüfung: 55 fehlerhafte Konfigurationen (23.11.2026)

Wegwerfskript `mutationen.py` (Scratchpad): `winkel_test.yaml` mit je einer Änderung (getippter Schlüssel, fehlende Pflichtfelder, 0, negativ, nan, inf, Text statt Zahl, widersprüchliche Auswahlen, leere Listen, doppelte Namen, Version, Bauraum) durch `lies_konfiguration`. **Ergebnis:** alle fehlerhaften Eingaben ergeben `ValueError` mit deutscher Meldung und Feldnamen, kein Traceback, keine stille Annahme; fehlende oder falsche Geometriedatei meldet der Aufbau (`pruefe`, Rückgabe 1). **Lücke:** `experte` nahm jeden Schlüssel an, obwohl nur `glaettungsschritte` und `stuetzgewicht` gelesen werden; das Konzept führt dort Filterradius, p, beta, Iterationen, Bewegungsgrenze und Löser als Beispiele (Abschnitt Konfigurationsbeispiel), die das Programm **nicht** liest. Jetzt eine Warnung (`EXPERTE_GELESEN` in `config/lesen.py`), kein Fehler, weil `test_experte_bleibt_erhalten` und `test_andere_angaben_im_experte_bleiben_erhalten` das Erhalten fremder Schlüssel verlangen. **Offen, Entscheidung beim Nutzer:** Entweder die im Konzept genannten Expertenwerte anschließen oder die Zeile im Konzept auf das tatsächlich Gelesene kürzen. Nicht geprüft: Fehler, die erst nach dem Einlesen auftreten (Aufbau, Zonen), außer fehlender Geometriedatei.

### Linux-Testlauf vor V1 (23.11.2026)

Messung ohne Codeänderung, siehe `docs/v2.md` Abschnitt 16 ("Befund des Linux-Testlaufs") und `docs/linux_testlauf.md`. Kurz: Installation aller Extras ohne Bauen, 5036 Tests bestanden, 3 fehlgeschlagen (zwei Windows-Annahmen der Tests, einer reihenfolgeabhängig), ein Lauf von Hand mit Nachweis läuft durch. Offen und vorgemerkt: die drei Testfehler, der hängende Prozessabschluss nach den Qt-Tests, die abgeschnittene Werkzeugleiste (Mindestbreite 1495 px mit Segoe UI, 1688 px mit DejaVu Sans), Prüfung auf echtem Linux-Desktop.

### Befehlsleiste mit Reitern (23.11.2026)

Anlass: Im Linux-Testlauf (WSLg) zeigte die Leiste gekürzte Beschriftungen. Gemessen mit `QToolButton.sizeHint`: 23 Knöpfe in einer Zeile brauchten 1495 px (Segoe UI) und 1688 px (DejaVu Sans). Auf Wunsch des Nutzers (Vorbild Fusion) gibt es jetzt Reiter: DATEI fest links, PROGRAMM fest rechts, dazwischen VORBEREITEN (Markieren, Symmetrie, Messen), RECHNEN (Übernehmen, Vorschau, Generieren, Prüfansicht), ERGEBNIS (Export). Die Gruppe WERKSTOFF entfiel, weil "Werte ändern ..." und "Profil speichern ..." schon im Bereich Material links stehen.

*Gemessen:* Breite 1495 -> 1116 (mit Werkstoff im Reiter) -> **1011 px** (Windows) und 1688 -> 1258 -> **1142 px** (Linux); alles in einer Zeile ohne Werkstoff wären 1390 bzw. 1572 px (nicht gebaut, Nutzer: "lassen wir es so"). Höhe 101 px (Windows). *Fehler unterwegs:* Die Leiste wuchs mit dem Fenster (447 statt 86 px); behoben mit fester Höhe, mit Test. *Nicht geprüft [A]:* Fenster unter 1011 px logischer Breite (kleine Bildschirme, hohe Skalierung); der gewählte Reiter wird nicht gespeichert. *Tests:* `tests/test_leiste.py` 24 bestanden, die Fensterreihe 986 bestanden; der volle Lauf steht aus.

### Nachtrag zum Linux-Testlauf: Testfehler behoben, Hänger geklärt (23.11.2026)

*Gemessen:* Windows voller Lauf 5076 bestanden, 1 übersprungen, 1778 s. Linux (WSL2, Ubuntu 24.04) nach den Korrekturen 5060 bestanden, 21 übersprungen, 0 fehlgeschlagen, 986,9 s, Prozessende 32 s nach der Zusammenfassung. Vorher hing der Prozess über 1019 s an einem modalen Fehlerdialog des Haken-Codes (`py-spy dump --native`); Ursache und Behebung in `docs/v2.md` Abschnitt 16. Geändert wurden nur Tests (`conftest.py`, `tests/hilfen_pymoto.py`, fünf pyMOTO-Tests, `test_einzelinstanz.py`, `test_sopt_doppelklick.py`, neu `test_fehlerhaken_zurueck.py`), nichts am Programm.

*Angenommen und offen:* Der Fehler "already deleted" beim Zerstören des Fensters unter Linux (`QtInteractor.close`) ist nicht untersucht; ob die echte Oberfläche beim Schließen unter Linux einen Fehlerdialog zeigt, ist ungeprüft. Die Reihenfolge-Ursache des pyMOTO-Fehlers ist nur plausibel, nicht nachgestellt. Die Oberfläche auf einem echten Linux-Desktop und macOS stehen aus.

### Nachweis-Speicher aus der Tetraederzahl (23.11.2026, Entscheidung des Nutzers: ja)

*Geändert:* `optimize/speichergrenze.py`: `schaetze_speicher` und `pruefe_speicher` nehmen optional `material_mm3` und `voxelkante_mm`; dann ist der Nachweis `NACHWEIS_GB_JE_TETRAEDER` (3,7e-5 GB = 37 kB) mal `TETRAEDER_JE_VOLUMEN_UND_KANTE` (11) mal V / k^3, k = `nachweisnetzgroesse(h)` = max(h, 2 mm) (die Konstante liegt nur in `validation/am_netz.py`). `materialvolumen_mm3` = (aktive Elemente mal Zielanteil + feste Elemente) mal h^3; `pruefe_speicher_aufgabe(aufgabe, frei)` bildet das aus der Aufgabe und ersetzt den Aufruf in `projekt.py`. Ohne Volumen gilt weiter der feste Ansatz 10,5 GB. Die Meldung vor dem Lauf nennt jetzt den Nachweis und die Tetraederzahl. `docs/konzept.md` Zeile 117 (Speicherbegrenzer) entsprechend angepasst, weil der Satz "Nachweis 10,5 GB" sonst nicht mehr stimmte.

*Gemessen:* Die Faktoren (10 bis 11 Tetraeder je V/k^3, 34 bis 37 kB je Tetraeder) stammen aus vier Bauteilen (Einträge oben, 23.11.). Neu: `winkel_test` (Konfiguration der Beispiele, 3 Iterationen): Schätzung 26.482 Tetraeder und 1,0 GB; im Linux-Lauf mit 20 Iterationen hatte der Nachweis 30.374 Tetraeder, die Schätzung liegt also etwa 13 % darunter (Lauf mit 20 statt 150 Iterationen, nur grob vergleichbar). Tests: `tests/test_speichergrenze.py` 36 Tests, die Reihe zu Projekt, CLI, Nachweis, Analyse und Speicher 705 bestanden, 1 übersprungen.

*Angenommen und offen [A]:* (a) Der Kopfhalter bei 1,75 mm kommt auf rund 36 GB; das ist **extrapoliert** (größter gemessener Punkt 272.000 Tetraeder, der Fall liegt beim 3,6-Fachen). Der geplante Test mit 500.000 Tetraedern (rund eine Stunde, rund 17 GB) ist nicht gelaufen. (b) Dünne oder kleine Teile streuen von 9 bis 17 Tetraedern je V/k^3; der Ansatz 11 deckt die obere Streuung nicht ab. (c) Die Schätzung steht nur in der Meldung vor dem Lauf; `groesste_elementzahl` (Startkante der Voxel, `ui/entwurf.py`) rechnet weiter mit dem festen Ansatz, weil dort nur die Elementzahl bekannt ist. Beide laufen damit auseinander (anders als in der Lektion 27 gewünscht); ein Abbruch hängt aber nur an der Optimierung, der Nachweis warnt nur. (d) Die neuen Konstanten stehen im Konzept, aber nicht im Bericht (die älteren Speicherkonstanten auch nicht; vorgemerkt).

### Abschnitt `experte`: Konzept auf das Gelesene gekürzt (23.11.2026, Entscheidung des Nutzers: ja)

Das Konfigurationsbeispiel des Konzepts (Zeile 683) und `examples/beispiel_konfiguration.yaml` nannten als `experte`-Optionen Filterradius in z, p, beta, Iterationen, Bewegungsgrenze und Löser; **gelesen werden nur `glaettungsschritte` und `stuetzgewicht`** (`config/lesen.py`, `EXPERTE_GELESEN`; jeder andere Schlüssel gibt seit dem 23.11. eine Warnung). Die Kommentarzeile in beiden Dateien nennt jetzt nur noch die gelesenen Schlüssel; der Rest steht als "nicht gebaut" in `docs/verworfen_und_nicht_gebaut.md` (Teil B). Am Programm ist nichts geändert. Zusammenhang: die Wirkung der übrigen Optionen war nie getestet, ein Anschluss wäre eine eigene Aufgabe mit Messung (Bewegungsgrenze und p-Schritte sind in `docs/befunde.md` mit festen Werten gemessen).

### Bauteillage im Fenster: Namen, Farben, Raster, Empfehlung mit Rückfrage (23.11.2026, Wunsch des Nutzers)

*Anlass:* Das Feld "Bauteillage" zeigte Namen aus der Datei ("gelbe_flaeche"), Bettflächen wurden im 3D-Bild gar nicht gezeichnet, und die Empfehlung gab es nur über `voxwerk ausrichtung`. *Entschieden (Nutzer):* Namen "Bauteillage 1, 2, 3 ..."; je Lage eine Farbe und ein Raster auf der Fläche, dauerhaft; nach der Berechnung wird **gefragt**, welche Lage gilt; bei nur einer Lage weder Rechnung noch Empfehlung; Zwischenschichthaftung ist der wichtigste Punkt.

*Gebaut:* `ui/ausrichtung.py` (Namen, Farben, Tabellenzeilen, Voraussetzungen, ohne Qt); `ui/qt/szene.py` (`_zeichne_bettflaechen`: Raster aus quadratischen Zellen mit rundem Schritt, 8 Zellen je längerer Seite, gewählte Lage deckender; im Vorschau- und im Aufbau-Zustand); `ui/qt/ausrichtungsdialog.py` (Faden `AusrichtungsWerk`, Tabelle, Rückfrage, Abbruch zwischen zwei Lagen); Knopf "Beste Lage" in der neuen Gruppe BAUTEILLAGE im Reiter VORBEREITEN; `stil.farbsymbol` (eine Stelle für das Farbquadrat); der Satz zur Grenze der Kurzrechnung steht nur noch in `manufacturing/orientation.py` (`HINWEIS_VOLLER_BAUMRAUM`, von Kommandozeile und Fenster benutzt; die Kommandozeile gibt ihn jetzt ohne die Sternchen aus). Eine neu angeklickte Lage steht sofort im Menü (vorher erst nach "Übernehmen").

*Gemessen:* Windows voller Lauf 5155 bestanden, 3 übersprungen, 1705 s; ruff sauber (`src`, `tests`, `spikes`). Linux (WSL): die neuen und die Leistentests 115 bestanden. Leistenbreite 1093 px (Segoe UI, vorher 1011 px). Ein Fehler unterwegs: Ein Hilfsskript hat `tests/test_ui_bauteillage.py` leer geschrieben (die Datei war noch nicht committet); sie wurde aus dem Gespräch neu aufgebaut, und das Skript prüft jetzt auf leere Dateien.

*Angenommen und offen [A]:* (a) Die **Rechenzeit der Kurzrechnung im Fenster ist ungemessen**; am Testteil des Nutzers brauchten zwei Lagen 316 s (`orientation.py`). (b) Raster und Dialog sind **nicht am Fenster angesehen** (nur Tests); das Raster ist ein Rechteck in der Bettebene, kein Zuschnitt auf die Kontur der Auflagefläche. (c) Der Abbruch wirkt nur zwischen zwei Lagen. (d) Die Farben (6, danach von vorn) sind gewählt, nicht an Farbfehlsichtigkeit geprüft. (e) Das Zeichnen der Lagen im Ergebnisbild (`zeichne_ergebnis`) fehlt. (f) Die Zwischenschichthaftung ist, wie im Konzept, ein P-Mittel über den vollen Bauraum; ob sie die Haltbarkeit "von Kraftpunkt zu Lager" für jedes Teil ausreichend trifft, ist an drei Teilen gemessen (`befunde.md`, Abnahme M7), nicht darüber hinaus. (g) Die Roadmap-Punkte "Kraft-Liste überarbeiten" (Nutzer, vor Ende v1) und die Abnahme M8 bleiben offen.
### Vorschau: Bauteil durchsichtiger mit Markierung, Zonen mit Kanten (24.11.2026)

Wunsch des Nutzers: Die Offset-Kanten gingen im undurchsichtigen Bauteil der Vorschau unter. Geändert
(`ui/qt/szene.py`): Mit mindestens einem Lager, einer Kraft oder einer geschützten Zone ist das Bauteil
auch in der Vorschau durchsichtig, mit Deckkraft 0,55 (`DURCHSICHTIG`, vorher 0,35); ohne Markierung bleibt
es massiv. Jede Zone hat Kanten (`zone_kanten_<n>`), und Zonen, die es nicht mehr gibt, werden entfernt.
*Gemessen:* 218 Tests der Oberfläche grün, ruff sauber; Bild am Winkel-Teil. *Angenommen:* 0,55 ist ein
Schätzwert nach Augenmaß, der Nutzer prüft ihn am Fenster. Verdeckte Kanten hinter dem Bauteil bleiben
sichtbar; ob sie ausgeblendet werden sollen, ist offen. Der volle Lauf (28 min) steht für diese Änderung aus.

*Nachtrag am 24.11.2026:* Lager und Kraft gingen im durchsichtigen Bauteil unter (je ein Rechteck aus 2 Dreiecken, im Farbfeld mit dem Bauteil gemischt). Jetzt liegt je Art eine deckende Fläche (Deckkraft 0,9) mit Rand darüber (`lager_flaeche`, `lager_rand`, `kraft_flaeche`, `kraft_rand`), nicht anklickbar; das Farbfeld bleibt für das Hervorheben unter dem Mauszeiger. *Angenommen:* Deckkraft 0,9 und Randbreite 3 sind Augenmaß; geprüft nur im Offscreen-Bild am Winkel-Teil, nicht im echten Fenster.

*Nachtrag am 24.11.2026 (Farbe der Offset-Zone):* Die Zone zu einem Lager ist blau, zu einer Kraft rot, zu einem Federlager türkis, sonst grün (`szene.zonenfarbe`, in der Flächenansicht und in der Umrissansicht). Die Zuordnung läuft über den Namen `<Name>_zone[n]` wie beim Bearbeiten (`ui/bearbeiten.zonen_zu`): Wer die Zone von Hand umbenennt, löst sie vom Lager und sie wird grün. *Angenommen:* dass die Namensregel die Zuordnung in jedem Fall trägt; eine Konfiguration von Hand mit gleichem Namensmuster würde ebenfalls gefärbt.

### Kanten vorne und hinten, Transparenz einstellbar (24.11.2026)

Wunsch des Nutzers: sichtbare Kanten normal, verdeckte feiner oder gestrichelt; Transparenz und die Art der verdeckten Kanten (wie sichtbare, gestrichelt, nicht sichtbar) in den Einstellungen.

*Neu:* `ui/kantenbild.py` (Merkmalskanten mit den Normalen der anliegenden Flächen; eine Kante liegt hinten, wenn alle anliegenden Flächen vom Betrachter wegzeigen; Striche werden als eigene Linien geschnitten, weil das Strichmuster der Grafikbibliothek hier nicht wirkt -- gemessen mit VTK 9.7, alle drei Muster blieben durchgezogen), `ui/darstellung.py` (Deckkraft und Kantenart, Ablage), `szene._Kanten` (zwei Akteure je Körper, Nachführung bei jeder Kamerabewegung, nur bei geänderter Verteilung), Gruppe „Darstellung in der 3D-Ansicht“ im Einstellungsfenster (Transparenz in Prozent, Auswahl der Kantenart). Kanten des Bauteils und der Zonen laufen darüber; die Deckkraft wirkt auf das Bauteil, sobald etwas darin liegt.
*Gemessen:* 28 neue Tests (Würfel von schräg oben: neun Kanten vorne, drei hinten; umgedrehte Windung; Striche; Kamerabewegung im Fenster; Einstellungen gemerkt), 889 Tests der Oberfläche grün, ruff sauber; Bilder am Winkel-Teil.
*Angenommen und offen:* (a) „Hinten“ ist eine **Näherung**: Eine Kante hinter einem Vorsprung gilt weiter als sichtbar; an stark gegliederten Bauteilen nicht geprüft. (b) Die Normalen setzen einheitlich umlaufende Dreiecke voraus; die Richtung wird am Vorzeichen des Volumens korrigiert, bei einem offenen oder inkonsistenten Netz kann das kippen. (c) Strichlänge (1/90 der Diagonale, Anteil 0,6) und Vorgabe Transparenz 45 % sind nach Augenmaß. (d) Rechenzeit je Kamerabewegung bei einem Teil mit sehr vielen Kanten (Kopfhalter, Hunderttausende Dreiecke) ungemessen. (e) Die Umrissansicht nach „Übernehmen“ (Linien der Zonen, Lager und Kräfte) kennt die Kantenarten nicht. (f) Der volle Lauf (28 min) steht für diese Änderung aus.

*Nachtrag am 24.11.2026 (Linien):* Der Nutzer fand die neue Darstellung „sehr pixelig“. Die Vorgabe der verdeckten Kanten ist deshalb wieder „wie sichtbare Kanten“ (durchgezogen, 2 Pixel, wie vor dem 24.11.), die Ränder der Lager- und Kraftflächen sind ebenfalls 2 Pixel breit (vorher 3). Gestrichelt und „nicht sichtbar“ bleiben in den Einstellungen wählbar. *Angenommen:* dass die dünnen Striche die Ursache waren; der Nutzer hat es nach der Rücknahme noch nicht bestätigt. Es gibt keine Kantenglättung (kein Anti-Aliasing) in der Ansicht, weder vorher noch jetzt; falls Linien weiter körnig wirken, ist das der nächste Schritt (gemessen am Fenster).

*Nachtrag am 24.11.2026 (Kantenglättung):* Der Nutzer: „in CAD-Programmen sieht es viel sauberer aus“. Es gab bisher **keine** Kantenglättung. Im Vergleich am selben Bild (Offscreen, Winkel-Teil): ohne Glättung treppige Linien mit hellen Pünktchen entlang der Kanten; FXAA glatt und ohne Farbänderung; MSAA ohne Wirkung (nach dem Start nicht mehr schaltbar); SSAA glatt, aber das Bild verfärbte sich. Gewählt FXAA (`szene.glaette_linien`, beim Anlegen der Ansicht und bei jedem Neuzeichnen). *Angenommen:* dass es auf der Grafikkarte des Nutzers genauso wirkt; nicht am echten Fenster gesehen. *Offen:* Der Nutzer sieht „manche verdeckte Kanten und manche nicht“. Wahrscheinliche Ursache (nicht gemessen): Die deckende Kraft- und Lagerfläche (Deckkraft 0,9) und die Zonenkörper verdecken Kanten dahinter, andere scheinen durch das durchsichtige Bauteil durch; zusätzlich ist „hinten“ eine Näherung (Rückseitenprüfung). Eine einheitliche Lösung bräuchte ein echtes Verdeckungsverfahren (zwei Zeichenebenen oder exakte Kanten aus dem CAD-Körper); noch nicht gebaut.

*Nachtrag am 24.11.2026 (Slider):* Die Transparenz im Einstellungsfenster ist ein Slider von 0 bis 100 % (Nutzer-Wunsch) mit Prozentanzeige daneben; 100 % heißt Deckkraft 0, es bleiben nur die Kanten und das, was im Bauteil liegt (`DECKKRAFT_MIN` von 0,10 auf 0,0). *Gemessen:* Am Wippe-Teil liefert `Kantenbild` genau dieselben 254 Kanten wie die frühere `extract_feature_edges` (kein Unterschied in beiden Richtungen); die gemeldeten „fehlenden Kanten an einer verdeckten Fläche“ gehen also nicht auf die neue Kantenaufteilung zurück. *Offen:* Ursache noch nicht gefunden; Kandidaten: Kanten unter 25 Grad Knick sind nie Kanten, Überlagerung durch Kraft-/Lagerfläche und Zonen, Verblassen hinter dem durchsichtigen Bauteil. Ob das Anklicken bei 100 % Transparenz noch trifft, ist ungeprüft.

*Nachtrag am 24.11.2026 (Kantenart „fein und blass“):* Verdeckte Kanten waren in der Vorgabe „wie sichtbare“ zu gut zu sehen. Neue vierte Art `fein`: ganze Kanten, 1 Pixel, Deckkraft 0,4 (`KANTEN_BLASS`, nach Augenmaß [A]); sie ist die Vorgabe. Die anderen drei bleiben wählbar. Die Vorgabe wechselte an diesem Tag dreimal (gestrichelt, wie sichtbar, fein); der Nutzer entscheidet am Fenster.

*Nachtrag am 24.11.2026 (Intensität der verdeckten Kanten):* Die Auswahl der Kantenart (wie sichtbar, fein, gestrichelt, aus) ist ersetzt durch einen Slider **Intensität der verdeckten Kanten** von 0 bis 100 % (100 = wie die sichtbaren Kanten: Breite, Farbe, volle Deckkraft; 0 = nicht mehr zu sehen; dazwischen Deckkraft = Intensität und 1 Pixel breit) und einen Haken „gestrichelt“. Vorgabe 40 %, durchgezogen. Die Ablage speichert `kanten_intensitaet` und `gestrichelt`; der alte Eintrag `verdeckte_kanten` wird nicht mehr gelesen (also gilt nach dem Update die Vorgabe, nicht der alte Wert). *Angenommen:* 40 % und die Linienbreite 1 unterhalb von 100 % nach Augenmaß [A]. 221 Tests der Oberfläche und der Einstellungen grün, ruff sauber.

*Nachtrag am 24.11.2026 (verdeckte Kanten in eigener Ebene):* Nutzer: „manche verdeckte Kanten sieht man, manche nicht“. *Gemessen* am Wippe-Teil (Kantenpixel ohne Körper gegen Bild mit Körper): Der Anteil der Kantenpixel ohne Kontrast zum Körper stieg mit jeder durchsichtigen Schicht davor (nur Körper 8,6 %, mit Raster 24,8 %, mit Zonen 23,9 %, mit Lager/Kraft 23,6 %, alles 37,9 %). Ursache also: Jede durchsichtige Schicht vor einer verdeckten Kante schwächt sie weiter ab; wo mehrere liegen, verschwindet sie. *Geändert:* Die verdeckten Kanten (Bauteil und Zonen) liegen in einer zweiten Zeichenebene (zweiter `vtkRenderer`, Lage über der Hauptebene, gleiche Kamera, nicht interaktiv, FXAA), die nach allem anderen und ohne Tiefenvergleich zeichnet; sichtbare Kanten, Bauteil und alles Anklickbare bleiben in der Hauptebene. Der Akteur steht dadurch nicht mehr in `ansicht.actors`, Zugriff über `szene.verdeckte_kanten_akteur`. *Gemessen danach:* derselbe Anteil von 41 % auf 21 % (Hauptebene gegen Ebene, alle Schichten). *Angenommen und offen:* (a) Verhalten im echten Qt-Fenster (Mausdrehen, Anklicken, Größenänderung, Schließen unter Linux) nicht gesehen; (b) die FXAA-Glättung der zweiten Ebene nur im Offscreen-Bild gesehen; (c) Der Rest der Messgröße kommt von dunklem Hintergrund unter den Kanten, nicht von fehlenden Kanten (ungeprüft); (d) „hinten“ bleibt die Rückseiten-Näherung. 903 Tests der Oberfläche grün, ruff sauber.

*Nachtrag am 24.11.2026 (CAD-Kanten ohne Knick):* Nutzer: „manche Kanten werden nicht dargestellt“. *Gemessen* mit OCP an den STEP-Teilen der Beispiele (Kanten des CAD-Körpers, Winkel der anliegenden Flächennormalen in Kantenmitte): Wippe 45 Kanten, davon 10 tangential (< 25 Grad); U-Halter 51, davon 8; Wandwinkel 48, davon 2; Kopfhalter 54, davon 0. Diese Kanten zeichnen CAD-Programme, im Dreiecksnetz haben sie keinen Knick und fielen durch die Schwelle von 25 Grad. *Geändert:* `Kantenbild` nimmt je Dreieck die CAD-Flächennummer (`geometrie.flaechennummer`, bei STEP vorhanden, deckt sich mit der Dreieckszahl); eine Kante zwischen zwei verschiedenen CAD-Flächen ist eine Kante, auch ohne Knick. Wippe: 254 auf 264 Netzkanten. Für STL-Teile gibt es keine Flächennummern, dort bleibt die Knick-Schwelle. 185 Tests der Oberfläche grün, ruff sauber. *Offen:* das zweite Problem (verdeckt oder nicht verdeckt): Die Einteilung bleibt die Rückseiten-Näherung; geplant ist eine Strahlprüfung je Kantenstück gegen das Bauteil (verdeckt, wenn der Strahl von der Kamera das Bauteil vorher trifft), mit Rückfall auf die Näherung während der Kamerabewegung; noch nicht gebaut.

*Nachtrag am 24.11.2026 (Ansicht „Original“ entfällt):* Nutzer: „es fehlt nur noch im Original“ und „Original und Entwurfsraum als ein Fenster; das Original-Fenster ganz raus“. Die Ansicht „Original“ (das Bauteil allein, massiv, ohne Markierungen; `zeichne_vorschau` mit dem Aufbau) ist entfernt: Eintrag, Konstante `ANSICHT_ORIGINAL`, Zweig in `_ansicht_gewaehlt`, Übersetzungseintrag. Der Entwurfsraum zeigt dasselbe Bauteil, mit Transparenz 0 % ebenfalls massiv. **Geblieben:** „Spannung Original“ (die Spannung des Originalteils), das ist eine andere Ansicht. Ein unbekannter Name (auch der alte „Original“) fällt auf den Entwurfsraum zurück. `zeichne_vorschau` dient weiter der Vorschau eines Entwurfs ohne Lager. 194 Tests grün, ruff sauber. *Offen:* Der Lauf des vollen Tests (im Hintergrund gestartet vor dieser Änderung) deckt diese Änderung nicht ab.

### M8-Test, zwei Fehler behoben (24.11.2026)

Gemeldet vom Nutzer beim Durchklicken (Windows): **(1)** Wer Definitionen löscht, sieht sie weiter im 3D-Bild. **(2)** Beim Öffnen eines Bauteils ist schon eine Bauteillage gewählt, obwohl keine festgelegt wurde.

**(1) Löschen.** *Ursache (gemessen am Winkel-Beispiel):* Nach dem Schließen der Liste blieben alle Akteure (Lager, Kraft, Zonen) im Bild, bis „Übernehmen“ die Aufgabe neu baute. Dazu zwei weitere Reste: Kraftpfeile wurden nie aufgeräumt, und die Einfärbung einer gelöschten Lager- oder Kraftfläche am Bauteil ging nie zurück. *Behoben:* `_definitionen_neu_zeigen` baut die Szene aus der Konfiguration neu auf (schon geladenes Bauteil, keine Neuladung, Kamera bleibt), nach der Liste und nach dem Bearbeiten per Klick; `zeichne_markierungen` setzt die Einfärbung zurück; `_zeichne_kraftpfeile` räumt zuerst alle alten Pfeile weg; `_zeige_markierungen` nutzt nach dem Öffnen eines Projekts (keine Vorschau, nur Aufbau) das Druckkoordinatensystem des Aufbaus (vorher zeigte sich eine neue Markierung dort erst nach „Übernehmen“). 8 neue Tests.

**(2) Vorgabelage.** *Ursache:* `entwurf_aus_modell` (und `wechsle_modus` von isotrop nach FDM) legten selbst die Lage „flach“ an und wählten sie. Das widerspricht dem Konzept („Das Programm wählt nie eine Richtung, die der Nutzer nicht genannt hat“). *Behoben:* Der Entwurf hat keine Bettfläche und `richtung_wahl` steht auf `kurzsimulation`; das Menü zeigt „(noch nicht gewählt)“. `lade_vorschau` zeigt das Bauteil ohne Lage nur auf ausdrückliche Option (`ohne_lage_zeigen`, nur für die Ansicht, nach unten verschoben); `baue_aufgabe` ruft ohne die Option auf und lehnt eine fehlende Lage weiter ab (ein Test hat dort zuerst eine Aufweichung gezeigt). Beim Öffnen erscheint kein Warnfenster mehr, die Statuszeile sagt, dass die Bauteillage zuerst fehlt. `was_fehlt` nennt die fehlende Lage, damit „Speichern“ keine Datei schreibt, die der Leser ablehnt (Mindestens eine Bettfläche ist nötig). `_lage_menue_auffrischen` wählt nie still die erste: Eine schon gewählte Lage bleibt; gewählt wird sonst nur, wenn der Nutzer genau eine angelegt hat; bei mehreren ohne Wahl steht „(noch nicht gewählt)“. Isotrop unverändert. 10 neue Tests, 4 alte Erwartungen angepasst (Entwurf).
*Angenommen und offen:* Wer genau eine Lage anlegt, hat sie damit gewählt (Auslegung, nicht vom Nutzer bestätigt). Die neutrale Ansicht ohne Lage zeigt das Bauteil in seiner Modelllage; ob der Nutzer das so erwartet, ist ungeprüft.
*Gemessen:* 1148 Tests der Oberfläche, des Entwurfs, des Aufbaus, der Kommandozeile und der Analyse grün; ruff sauber. Dazu der Linux-Befund (Renderfenster beim Schließen beenden): 834 bestanden, 0 Meldungen „already deleted“ (vorher eine je Fenster).

### Recherche zum Rechenaufwand (24.11.2026)

Anlass: M8-Test am Wandwinkel (30 min, PC stark belastet, Ergebnis aus drei losen Teilen). Der Nutzer will nicht Werte herunterdrehen, sondern dass das Programm mit seinen Wünschen umgeht, und fragte, wie andere Programme es machen. Ausführlich in `docs/recherche_rechenaufwand.md`. *Gemessen:* Von den rund 30 min waren 10,2 min Optimierung (150 Iterationen, im Mittel 4,1 s) und **19,3 min Nachweis am Netz (64 %)**. *Aus der Literatur (nur Kurzfassungen gelesen, nicht nachgerechnet):* Altair Inspire nutzt dieselbe Regel (Mindestdicke = 3 x Elementgröße) und kennt dieselbe Speichergrenze; Fusion rechnet in der Cloud; matrixfreie Löser (TOP3D_XL) brauchen höchstens rund 0,5 kB je Element gegen unsere 8 bis 11 kB. Sechs Arbeitspakete (A bis F) mit grober Wirkung und Risiko sind aufgelistet, **nichts beschlossen oder gebaut**; die Pakete C, D und F würden das Konzept ändern und brauchen zuerst die Freigabe des Nutzers. Der v1-Release ist auf Wunsch des Nutzers verschoben.

*Nachtrag am 24.11.2026 (Profil, Priorität):* Nach der Freigabe des Nutzers (Konzept darf sich ändern, solange schneller und physikalisch genau) habe ich eine Iteration des Wandwinkels profiliert (`docs/recherche_rechenaufwand.md`, Abschnitt 5): kein einzelner Hebel; Zustandsgleichung 32 %, Ableitungen 12 %, MMA 9 %, Rest 43 %; je aktivem Element auf Höhe anderer CPU-Programme. Meine frühere Aussage „angesammelte Matrizen“ ist korrigiert (Feinstufe matrixfrei, Grobstufen Galerkin). Gebaut: `prioritaet.niedrige_prioritaet` (Windows, Klasse „unter normal“ für die Dauer des Laufs, im `Laufwerk`); 23 Tests, ein Fehler im ersten Entwurf (32-Bit-Handle) vom Test gefunden. Wirkung auf die Bedienbarkeit **nicht gemessen**.

### Teil nach der Optimierung: gemessen und gekürzt (24.11.2026)

Nutzer: Die Iterationen dauern nicht so lange, der Teil danach mit dem Netz zu lang. *Gemessen* (Nachrechnung des Wandwinkel-Laufs mit `fortsetze` auf einer Kopie des Ergebnisordners, eigener Zwischenspeicher, Priorität „unter normal“, 1 Zusatziteration; Zeitstempel je Meldung; Rechner gleichzeitig mit anderen Programmen belastet [A: Zeiten eher zu lang]): gesamt **21,1 min** nach dem Checkpoint. Nachbearbeitung 43 s, Festigkeit am Voxelmodell 35 s, voller Entwurfsraum 34 s (zusammen 2,4 min, 11 %). **Nachweis am Netz** 316 s (5,3 min, 25 %): Vernetzen 211 s, Aufbau, Löser 100 s (CG mit AMG, 86 Iterationen, 730.965 Freiheitsgrade, 162.907 Tetraeder), Spannung 4 s. **Spannung am Original** 798 s (**13,3 min, 63 %**): Vernetzen 368 s, Löser 411 s (68 Iterationen, **704.354 Tetraeder**, 4,3-mal so viele wie der optimierte Teil), Spannung 19 s. Sie dient nur der Ansicht „Spannung Original“ und ändert keine Zahl des Nachweises (Code und Test).
*Geändert:* Die Voreinstellung „Spannung am Original rechnen“ ist **aus** (Fenster, Optimierungseinstellungen der Bibliothek, Projektdatei; alte Dateien ohne das Feld gelten ebenfalls als aus). Der Knopf „Spannung am Original jetzt rechnen ...“ rechnet sie auf Wunsch einmal, danach kommt sie aus dem Zwischenspeicher. Wer die Ansicht schon in der Optimierungseinstellung eingeschaltet hat, behält sie. Die Kommandozeile (`voxwerk rechne`) rechnet das Original weiter, außer mit `--kein-original`. Erwartet: aus 21 min werden rund 8 min; **nicht nachgemessen**. 313 Tests grün, ruff sauber.
*Offen, nach Größe geordnet:* Vernetzen (fTetWild) 211 s + 368 s, Löser 100 s + 411 s; Nachweis und Original zusammen sind 40 % Löser, 46 % Vernetzen.

*Nachtrag am 24.11.2026 (Kommandozeile angeglichen):* `voxwerk rechne` und `voxwerk projekt-anlegen` rechnen die Spannung am Original wie das Fenster nur noch auf Wunsch: neuer Schalter `--mit-original`; `--kein-original` bleibt erlaubt (jetzt dasselbe wie die Voreinstellung); beide zugleich sind ein Fehler; im Projekt überstimmt ein ausdrückliches `--kein-original` die gespeicherte Einstellung. 7 neue Tests, 111 bestehende der Kommandozeile und des Nachweises grün, ruff sauber. README angepasst.

*Nachtrag am 24.11.2026 (Vernetzer-Messversuch):* fTetWild-Einstellungen am Wandwinkel gemessen (`docs/recherche_rechenaufwand.md`, Abschnitt 7). Basis 209 bis 211 s, 162.000 Tetraeder; 20 oder 40 Verbesserungsschritte 186 bis 188 s (−10 %) bei gleicher Qualität; Abbruchenergie 20 ohne Gewinn; `coarsen` 36 % weniger Tetraeder, aber langsamer und schlechter; Optimieren aus 11-mal schneller, Netz unbrauchbar. fTetWild ist nicht bitgleich (Tetraederzahl streut 0,2 % am großen, 3 % am kleinen Teil). **Nichts am Programm geändert:** Der Gewinn von 10 % des Vernetzens lohnt keinen Eingriff. Der Hebel bleibt die Zahl der Tetraeder (Größenfeld); dafür fehlt der Genauigkeitsvergleich.

### Wandwinkel: warum Kraft und Lager nicht verbunden waren (24.11.2026)

Der M8-Lauf (30 min) endete in drei losen Teilen. *Gemessen* (Wegwerfskripte `verbindung_analyse*.py`, `lagerauswahlen.py` im Scratchpad, am Ergebnisordner `examples/ergebnis`):
- Das Ergebnisnetz besteht aus **einem Hauptkörper (128.629 mm³) am Kraftende** (y −225 bis −170 mm im Druckkoordinatensystem) und **zwei losen Ringen von je 365 mm³** (die eingesetzten Schutzzonen der Lagerbohrungen bei y −160 und −40 mm).
- Das **optimierte Dichtefeld** selbst hat auf den 130 mm zwischen Hauptkörper und Lagerbohrungen höchstens Dichte 0,01. Das Netz verliert dort nichts (0 Elemente mit Dichte ≥ 0,5404 fehlen im Netz).
- **Ursache: die Lagerdefinition.** Von den 8.914 gesperrten Knoten kommen nur 72 von den zwei Bohrungen (Zylinder, je 36 Knoten). **5.304 stammen von zwei „Ebenen“** (`lager1` Auswahl 1 mit 3.784 Knoten über y −226 bis −25, x −1,5 bis 178,5; Auswahl 2 mit 1.520 Knoten, y −226 bis −156). Eine Ebene ist unendlich: Sie sperrt **jede** Stelle des Bauteils, die auf ihr liegt. Die Lagerknoten liegen deshalb zu 43 % (3.792) im Bereich des Hauptkörpers am Kraftende; der kürzeste Abstand einer Lastknoten zu einem Lagerknoten beträgt **1,5 mm**. Der Optimierer baut einen kurzen Lastweg zu diesen unbeabsichtigten Lagern; die Bohrungen bleiben unversorgt.
- Wahrscheinliche Herkunft der beiden Ebenen: Beim Anklicken einer **gekrümmten Fläche** (hier vermutlich die Senkung der Bohrung, ein Kegel) findet das Fenster weder Zylinder noch Ebene und **fällt auf die Ebene durch den Treffer zurück** (`_flaechenfund`: „dann bleibt es bei der Ebene durch den Treffer“). *Nicht geprüft:* welche Fläche genau angeklickt wurde.
- Die Warnungen im Bericht deuteten darauf hin („Lager 'lager1': Nur 23 % der Angriffsknoten hängen im Ergebnis an Material“), nennen aber nicht die Ursache.
*Vorschlag, nichts gebaut:* (a) Beim Prüfen warnen, wenn eine Ebene mehrere **getrennte** Flächenstücke trifft oder weit über das angeklickte Stück hinausreicht; (b) eine Ebenenauswahl auf das angeklickte Flächenstück begrenzen (Mittelpunkt, Achsen und Kanten sind im Fenster schon bekannt, `Ebenenfund`); (c) für gekrümmte Flächen die **CAD-Fläche** (Flächennummer je Dreieck) als Auswahl speichern oder das Anklicken mit Meldung ablehnen. Für den Wandwinkel selbst: die zwei Ebenen entfernen und nur die Bohrungen als Lager behalten.

### Ebenenauswahl begrenzt, Warnung für alte Dateien (24.11.2026)

Folge der Wandwinkel-Analyse (oben). *Gebaut, mit Tests:*
- **`Ebene` mit `begrenzung`** (`geometry_in/auswahl.py`): Ein Quader um das Flächenstück; außerhalb ist der Abstand unendlich. Ohne Begrenzung bleibt die Ebene unbegrenzt wie bisher (Dateien von Hand, Symmetrie, Bettfläche). Lesen, Prüfen (Felder, senkrechte Achsen, positive Kanten, deutsche Meldungen), Schreiben und Rückdrehen ins Druckkoordinatensystem.
- **Klick:** `auswahl_aus_klick(..., art="lager"|"kraft", fund=Ebenenfund)` setzt die Begrenzung (Stück plus 2 mm Rand, halbe Dicke 3 mm). **Ohne ebenes Stück (gekrümmte Fläche) wirft es** eine Meldung mit dem Weg (ebene Fläche oder Bohrung anklicken); das Fenster zeigt sie, das Strg-Sammeln ebenso. Der geschützte Bereich behält seinen eigenen Satz. Ein Zylinder bleibt ein Zylinder.
- **Warnung beim Aufbau** (`geometry_in/aufbau._knoten_einer_auswahl`): Trifft eine unbegrenzte Ebene bei Lager, Kraft oder Feder mehrere getrennte Stücke (Knotengitter, 26er-Nachbarschaft nach einer Aufweitung; Stücke unter 10 Knoten oder 2 % zählen nicht), steht im Bericht und im Fenster, wie viele Stücke und wie viele Knoten je Stück, und wie man es behebt. Eine Warnung, kein Abbruch.
- *Gemessen:* 33 neue Tests (Auswahlobjekt, Datei, Klick, Fenster, Warnung am U-Teil mit zwei gleich hohen Stegen: 2 Stücke zu je 100 Knoten gemeldet, begrenzte Ebene sperrt halb so viele Knoten und meldet nichts), 1253 bestehende der Oberfläche, des Aufbaus, der Konfiguration und der Kommandozeile grün; 6 bestehende Tests mussten ein Flächenstück mitgeben, weil sie unbegrenzte Ebenen aus Klicks nachstellten (Hilfe `tests/hilfen_ebenenfund.py`).
- *Angenommen und offen:* (a) Rand 2 mm und Dicke 3 mm sind nach der größten Voxelkante (2 mm) gewählt [A]; (b) ein ebenes Stück mit mehreren **fast gleichen** Ebenen (Fund aus der Knickwinkelsuche) wird durch sein umschließendes Rechteck begrenzt: Ein anderes Stück in genau diesem Rechteck und in derselben Ebene würde mitgenommen; (c) gekrümmte Flächen (Senkung, Verrundung) lassen sich nicht mehr als Lager oder Kraft anklicken; **Erweiterung offen:** die CAD-Fläche (Flächennummer je Dreieck) als Auswahl, dann gingen auch Kegel; (d) bestehende Dateien mit unbegrenzten Ebenen rechnen wie bisher; nur die Warnung ist neu; (e) der Wandwinkel selbst ist **nicht neu gerechnet**.

*Nachtrag am 24.11.2026 (zweites Kriterium der Warnung):* Das erste Kriterium (getrennte Flächenstücke) fand am echten Wandwinkel **nichts**: Die Knotenwahl nimmt alle materiellen Knoten im Abstand einer Voxelkante, also auch Knoten im Inneren; eine schräge Ebene durch die Wand wählt deshalb **einen zusammenhängenden Schnitt**, keine getrennten Stücke. Deshalb zusätzlich: **Anteil der Knoten an der Oberfläche** (`RANDANTEIL_MIN` = 0,45, `_randanteil`). Gemessen (Voxelkante 1,5 mm): Schnitte durchs Innere 0,20 bis 0,34, Flächen 0,55 bis 0,74 (auch schräge 45-Grad-Fläche 0,73, Bohrungen 0,79); Wandwinkel: die zwei Ebenen 0,16 und 0,19, die Kraftfläche 0,57. Nur ein sehr kleines Teil (Würfel 9 mm) überlappt und bleibt ohne Warnung. Am echten Wandwinkel kommen jetzt **genau zwei Warnungen** (lager1 mit 16 %, lager1 (Auswahl 2) mit 19 %), keine für Kraft und Bohrungen. 1426 Tests der Oberfläche, des Aufbaus, der Konfiguration, der Kommandozeile und des FE grün. *Offen:* Schwelle stützt sich auf einfache Formen und einen echten Fall [A]; der Wandwinkel ist mit korrigierten Lagern noch nicht neu gerechnet.

*Vorgemerkt (Nutzer, 24.11.2026):* **Senkungen für Schrauben (Kegel) lassen sich nicht schützen.** Seit der Begrenzung der Ebenen wird eine gekrümmte Fläche als Lager oder Kraft abgelehnt, ein geschützter Bereich braucht Zylinder oder Ebene. Der Nutzer will das erst nach der Beschleunigung angehen. Ansatz: die CAD-Fläche (`geometrie.flaechennummer`) als Auswahl und eine Zone um sie. Nicht gebaut.

*Fehler im M8-Test behoben (24.11.2026, „Doppelte Namen in 'druckrichtungen': Bauteillage 1“):* Ursache nachgestellt: „Speichern unter“ öffnet das Projekt aus der Datei neu (`_wechsle_zu_projekt` ruft `oeffne`); die vorgemerkte Lage stand danach in der Datei **und** noch in `_neue`, `aktuelle_konfiguration()` fügte sie ein zweites Mal ein, und der Lauf scheiterte am Namensprüfer. Bisher selten sichtbar, weil jedes neue Modell schon die fertige Lage „flach“ mitbrachte und der Nutzer sie nicht neu anklickte; seit heute (keine Vorgabelage) ist es der Normalfall. *Behoben:* `_vergiss_vorgemerktes` leert `_neue`, die gesammelten Stellen und die gemerkten Symmetrieklicks beim Öffnen und beim Anlegen eines neuen Modells (auch Markierungen eines früheren Dokuments konnten sonst ins nächste geraten). 2 neue Tests, 1003 Tests der Oberfläche, der Projekte und der Läufe grün. *Offen:* Ein laufendes Fenster mit altem Stand hat die doppelte Lage im Speicher; **dort nicht speichern** (die Datei hätte zwei gleiche Namen und ließe sich nicht mehr öffnen), sondern verwerfen und das Projekt neu öffnen.

### Lose Splitter am fertigen Netz entfernt (25.11.2026)

**Anlass (gemessen):** Wandwinkel2, 1,2 mm Voxel, 150 Iterationen (Lauf 24.11.2026 22:55). Die Netzprüfung meldete "11 lose Teile" und beanstandete das Ergebnis. Nachgemessen (`trimesh`, `split`): **ein** Körper mit 190.300,8 mm^3 plus **10 Splitter von zusammen 1,7 mm^3** (0,0009 %), alle kleiner als eine Voxelkante (größter 3,1 x 0,6 x 1,8 mm), neun davon entlang einer sehr dünnen Rippe bei x = 69 mm (Druckkoordinaten). Ursache (angenommen, nicht einzeln belegt): Das Glätten zerreißt die Rippe.

**Geändert:** `postprocess.netz.entferne_splitter(netz, grenze_mm3)`; `fertiges_netz` ruft sie nach `zu_netz` (also auch für `netz_optimiert`) und nach dem CAD-Boolean mit der Grenze `KRUEMEL_VOXEL * Voxelvolumen` (4 Voxelvolumina) auf und warnt im Bericht mit Zahl, Volumen und Anteil. Der größte Körper und Hohlräume (negatives Volumen) bleiben immer. `KRUEMEL_VOXEL` steht jetzt einmal in `postprocess/netz.py` (vorher in `projekt.py`; Herleitung nicht doppelt).

**Gemessen, Wirkung:** am echten Ergebnis 10 Körper entfernt, Volumen **190.302,51 -> 190.300,82 mm^3 (-1,69 mm^3)**, danach 1 Körper, `pruefe_netz` ohne Mangel, 0,27 s. Die Masse ändert sich um 0,0009 %; die Festigkeit nicht (die Splitter hingen an keinem Lager).

**Nicht gelöst (bleibt offen):** Die dünne Rippe selbst (742 Stellen unter der Mindestdicke, 0,43 % der Fläche; 8 Brückenstellen, Spannen 5 bis 17 mm) bleibt. `b1n` war nicht einschaltbar (siehe Bericht). Auffällig, noch ungeklärt: Brückenmeldung in Schicht 1 (z = 0,3 mm) bei (37,4; -192,2). Die Schwellensuche zielt auf das Volumen *vor* dem Entfernen; die Abweichung ist die oben genannte.

**Tests:** `tests/test_netz_splitter.py` (7), 2 neue in `tests/test_fertigstellen.py`; 195 Tests der betroffenen Bereiche grün, ruff sauber. Volle Reihe noch nicht gelaufen.

### Wandwinkel2: Brücke in Schicht 1 und dünne Rippe, Befund (25.11.2026, nur Analyse, kein Code)

**Schicht-1-Meldung (gemessen).** Bei (37,4; -192,2) steht eine kleine Insel (3,5 mm^2 bei z = 0,3 mm, ab z = 0,6 mm 8 mm^2). Der tiefste Knoten dort liegt bei **z = 0,148 mm**, die Insel hängt also ein halbes Schichtmaß über dem Bett; der Schnitt bei z = 0,15 mm trifft nur 0,0 mm^2. Die Prüfung rechnet sie deshalb gegen die darunterliegende Schicht (nicht gegen das Bett) und meldet 15,21 mm Spanne. Das ist die bekannte Unterseitenwelligkeit der Glättung (`brueckenpruefung.py`, Kommentar zu `bett`; `befunde.md` 11.10.2026), kein neuer Fehler. Angenommen, nicht geprüft: dass die Insel vom Glätten angehoben wird und nicht schon im Voxelmodell fehlt.

**Dünne Rippe (gemessen am Dichtefeld).** Bei x = 69 mm, y = -134 bis -197 mm, z = 8 bis 16 mm (Druckkoordinaten) steht eine **schräge Wand von 1 bis 2 Voxeln Dicke** (1,2 bis 2,4 mm) mit Dichten von nur 0,5 bis 0,9: eine 45-Grad-Wand, wie sie der Überhangfilter erzeugt. Am Netz wird daraus 0,4 bis 1 mm. Filterradius 6,15 mm und `d_rechnen` 3,6 mm verhindern das nicht, weil bei Projektion beta = 16 eine dünne Wand mit Dichte über 0,5 stehen bleibt. Grauanteil des Ergebnisses 3,7 %.

### Warum b1n am Wandwinkel2 nie einschaltet: Messung am Checkpoint (25.11.2026, nur lesend)

Skript (Wegwerf, nicht im Repo): Aufgabe aus `.oberflaeche.yaml` des Laufs, `x` aus `checkpoint.npz` (Iteration 150), `RobusteFormulierung.ero` bei beta = 16.
**Gemessen:** Verlauf: Phase in allen 150 Iterationen `v0`; Umschaltzustand im Checkpoint `pruefungen = 100`, `verschoben = 100`, `iteration = -1`. Ab Iteration 50 (p = 3, beta = 4, Grauanteil 0,17) war nur die Lastwegprüfung offen, und sie scheiterte bei jeder Prüfung.
Erodierter Entwurf (eta = 0,75, Schwelle 0,5): 8 Komponenten, die **eine** mit Lager trägt die Last. Die Prüfung zählt trotzdem **22 von 4040 Lastknoten** (0,54 %) als nicht getragen: eine **Knotenreihe** bei x = 3,6, y = -224,4 mm, z = 0 bis 25,2 mm, an der Kante der Kraftfläche, deren Elemente bei eta = 0,5 Dichten von 0,52 bis 0,54 haben und beim Erodieren unter 0,5 fallen. Bei eta 0,65 / 0,60 / 0,55 bleiben es 22, bei 0,50 noch 1.
Eine b1n-Auswertung an diesem x (Prüfung umgangen) **löst**: Nachgiebigkeit am erodierten Entwurf **74.715** gegen 50,2 am gedruckten (v0) -- also etwa das 1.500-Fache. **Angenommen, nicht isoliert:** Dass diese Zahl von den 22 Knoten stammt, deren Last auf Elemente mit E_min wirkt.
**Folgerung:** Die Prüfung ist hier nicht „das System ist unlösbar“, sondern „0,5 % der Last hängen an einer Kante ohne Material“. Der Kopfhalter-Fall (595 Lastknoten, 1.159 Elemente ohne Anschluss) ist ein anderer.

### b1n am Wandwinkel2 wirksam: drei Änderungen, gemessen (25.11.2026)

Alle Läufe: Wandwinkel2, 1,2 mm, 150 Iterationen, `--kein-nachweis`, Priorität niedrig neben laufendem Fenster (die Zeiten sind deshalb nur grob vergleichbar).

| Lauf | b1n | Nachgiebigkeit gedruckt | lose Teile | Brücken | zu dünn | Optimierung |
|---|---|---|---|---|---|---|
| 24.11. (Ausgang) | nie (100 x verschoben) | 50,2 | 11 | 8 | 0,43 % (742) | -- |
| a: Toleranz 2 % lose Lastknoten (9fe7849) | 50 bis 62, dann dauerhaft zurück | 50,05 | 1 (5 Splitter entfernt) | 6 | 0,36 % (702) | 31,9 min |
| b: + Aussetzen statt Zurücknehmen (5957e2d) | ab 50, 1 Iteration ausgesetzt | **47.835** (Fehler, siehe unten) | 1 | 0 | 0,02 % (113) | 34,3 min |
| c: + Elemente an Lastknoten fest (bb0a265) | ab 50, 1 Iteration ausgesetzt | **54,3** | 1 | **0** | **0,02 % (107)** | 33,5 min |

**Ursache in b (gemessen):** 22 Lastknoten bei x = 3,6 mm lagen 1,4 mm hinter dem Rand der angeklickten Kraftfläche (Rand der Begrenzung `BEGRENZUNG_RAND_MM` = 2 mm), außerhalb der Schutzzone. b1n verteilte ihre Last auf die übrigen Knoten, der Optimierer sah sie nicht mehr und entfernte das Material (je 4 aktive, 4 leere Elemente); am gedruckten Entwurf griff ihre Last an E_min an. **Behebung:** `geometry_in.aufbau.schuetze_lasteinleitung` macht jedes aktive Element an einem Lastknoten fest. Eine Last braucht Material, an dem sie angreift. Zwei Tests angepasst (`test_aufbau`, `test_analyse_ablauf`: dort war der alte Abriss "Lastknoten ohne Materialelement" das erwartete Verhalten).

**Nachgiebigkeit 54,3 statt 50,2 (+8 %):** Preis der robusten Formulierung bei gleicher Masse (199,4 g); dafür keine Stege unter der Mindestdicke mehr außer 0,02 % der Fläche. Restliche dünne Stellen bei (70,6; -203,7; 13,1), (96,5; -153,8; 12,9), (59,4; -94,5; 14,1) mm, je 8 bis 9 mm^2.

**Offen:** `BEGRENZUNG_RAND_MM` = 2 mm ist für die Last zu groß (wählt Knoten neben der Fläche); jetzt unschädlich, weil die Elemente fest werden, aber die Last greift dort 1,4 mm neben der Fläche an. Die volle Testreihe ist noch nicht gelaufen (48 betroffene Dateien: 1.151 grün vor der letzten Änderung).

### Abbruch bei Konvergenz wieder eingeführt (25.11.2026, Freigabe des Nutzers)

**Gemessen (Wandwinkel2, 1,2 mm, ohne Nachweis):** 110 gegen 150 Iterationen: Optimierung 25,2 gegen 33,5 min; Nachgiebigkeit 54,44 gegen 54,33 (+0,2 %); Auslastung 0,157 gegen 0,156; Masse 199,76 gegen 199,43 g; 2,7 % der Material-Voxel anders; Urteil gleich (alle Prüfungen bestanden außer Mindestdicke, 0,03 % gegen 0,02 %).
**Recherche:** OptiStruct (DESMAX 30, mit Fertigungsbedingungen 80, mit Spannungen 200; Abbruch bei Zieländerung unter 0,5 % zweimal), Abaqus (50 bzw. 80; Zieländerung unter 0,001 **und** mittlere Dichteänderung unter 0,005), Ansys (500 als Sicherheitsgrenze).
**Umgesetzt:** `Konstanten.konvergenz_abbruch` (Voreinstellung aus, `projekt.rechne_projekt` schaltet ein), `konvergiert(protokoll, k, ziel)`: über 3 Iterationen nach dem Ende der Fortsetzung, gleiche Phase, `aenderung_rms` <= 0,005, relative Zieländerung <= 0,001 je Schritt, Masse innerhalb `MASSE_TOLERANZ`. 150 bleibt Obergrenze. Die Entscheidung vom 29.10.2026 (feste Grenze) ist damit aufgehoben.
**Angenommen, offen:** nur an **einem** Teil gemessen; bei welcher Iteration das Kriterium am Wandwinkel2 greift, zeigt erst der nächste Lauf (aus dem Verlauf geschätzt 115 bis 120). An weiteren Teilen bestätigen.
**Tests:** `tests/test_konvergenzabbruch.py` (14); 538 + 60 Tests der betroffenen Dateien grün; volle Reihe vorher 5.315 grün, 12 Fehler in veralteten Tests behoben (351178c).
