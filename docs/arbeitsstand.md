# Arbeitsstand und Merkzettel

Mein Arbeitsdokument. Es beantwortet drei Fragen:

1. **Was ist fertig und was fehlt?** -- je Meilenstein, abgeglichen gegen
   `konzept.md`, nicht gegen mein Gedaechtnis.
2. **Welche Fehler habe ich gemacht und was folgt daraus?** -- damit sich
   dieselbe Art Fehler nicht wiederholt.
3. **Was faellt mir auf, ist aber gerade nicht dran?** -- damit es nicht
   verloren geht und nicht den laufenden Schritt aufhaelt.

Abgrenzung zu den Nachbardokumenten: `befunde.md` haelt **Messwerte und offene
Punkte am Konzept** fest, `umgebung.md` die **Umgebung**. Hier steht, wo die
Arbeit steht und was ich mir selbst merken muss.

Regel fuer mich: **Vor jeder Fortschrittsmeldung an den Nutzer hier
nachsehen.** Am 03.10. habe ich aus dem Gedaechtnis "nur noch zwei Punkte"
gemeldet, obwohl fuenf offen waren -- das war der Anlass fuer dieses Dokument.

---

## Stand je Meilenstein

### M0 Grundlagen und Spike-Tests -- abgeschlossen

| Spike | Stand |
|---|---|
| A Loeser | gelaufen; AMG mit Starrkoerpermoden gewinnt, 18,2 s bei 153.600 Elementen |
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
- [x] `fem/lasten.py`: verteilte Knotenkraefte aus Kraft und Moment
- [x] `geometry_in/druckkoordinaten.py`: Drehung, Pruefung der Bettflaeche
- [x] `geometry_in/voxel.py`: Gitteraufbau, Voxelisierung
- [x] `geometry_in/auswahl.py`: Zylinder, Ebene, Marker, Hohlzylinder, Quader
- [x] `config/`: Konfiguration und Materialprofile lesen und pruefen

**Offen:**

- [x] `geometry_in/laden.py`: STL ueber trimesh, STEP ueber Gmsh, Laengeneinheit
      aus der Datei gelesen. STL traegt keine -- deshalb OP-8, ein neues Feld
      `bauraum.einheit`
- [x] Aufbauschritt `geometry_in/aufbau.py`: Konfiguration + Geometrie ->
      `Aufgabe`, mit den Pruefregeln, die Geometrie brauchen. **Der erste
      vollstaendige Lauf von der YAML-Datei bis zur geloesten Verschiebung
      laeuft** (`test_die_aufgabe_laesst_sich_loesen`)
- [x] Kragbalken gegen Timoshenko als Test: Verhaeltnis 0,8605 -> 0,9507 ->
      0,9781 bei 351 / 1.875 / 11.907 Freiheitsgraden
- [x] Gradiententest gegen Differenzenquotient, isotrop und orthotrop, mit und
      ohne Zonen; dafuer `nachgiebigkeit_und_ableitung` im Operator
- [x] Vergleich mit CalculiX auf demselben Modell: Abweichung 1,3e-7, das ist
      die Druckgenauigkeit der .dat-Datei. Adapter in `validation/calculix.py`
- [x] **OP-1 beziffert**: starre Wandung macht das Bauteil 36 % steifer und
      zeigt am Lager ein Fuenftel der Beanspruchung

**M1 ist damit abgeschlossen.** Alle Pflichttests und Abnahmekriterien des
Konzepts sind erfuellt.

### M2 Filter, Projektion, Mindestgroesse, Zielmasse -- als Naechstes

Was schon bereitsteht:

- `nachgiebigkeit_und_ableitung` setzt die Schritte 3 bis 5 des verbindlichen
  Iterationsablaufs um
- Spike E hat Zonenmaske, Volumenbedingung und MMA-Lauf schon einmal gebaut --
  als Spike, nicht als Engine
- `FilterConv` von pyMOTO nimmt eigene Gewichte und loest damit OP-3

Zu tun: `design/` (Dichtefilter mit R_xy und R_z, Heaviside-Projektion mit
Fortsetzung), `optimize/` (Funktionale, MMA, OC als Vergleich), die internen
Konstanten festlegen, Mindestgroesse am binarisierten Ergebnis messen.

### M3 bis M8 -- noch nicht begonnen

Vorgemerkt fuer M2: `FilterConv` von pyMOTO nimmt eigene Gewichte und loest
damit OP-3 (Groesse der Filtermatrix).

---

## Eigene Fehler und was daraus folgt

Chronologisch. Die Lehren stehen gebuendelt am Ende.

| # | Fehler | Wie er auffiel |
|---|---|---|
| 1 | Spike C: Zug nur auf einer Stirnflaeche -- kein Gleichgewicht, Spannungen -20 bis +78 MPa statt 10 | Zahlen waren offensichtlich unsinnig |
| 2 | Spike C: Leser der .dat-Datei stolperte ueber die angehaengte Spalte "OR1" | Abbruch mit "kein Block gefunden" |
| 3 | `finde_programm` verliess sich auf `CONDA_PREFIX`; ohne aktivierte Umgebung nicht gesetzt | Direktaufruf der python.exe scheiterte |
| 4 | Vorabmessung Loeser: Last sass in einem leeren Element, dadurch war das **relative** Abbruchkriterium des CG trivial erfuellt -- gemeldet wurden 0,11 s statt 1,3 s, also Faktor 400 statt 35 | Nachpruefung am echten Residuum |
| 5 | Spike A: Gitter 60x31x31 -- pyMOTOs Mehrgitter verlangt gerade Kanten, genau dieser Loeser fiel aus der Messreihe | Meldung "must be divisible by 2" |
| 6 | Spike A: ctypes ohne `argtypes`, Prozess-Handle auf 32 Bit verstuemmelt, Speicher immer `nan` | Spalte war leer |
| 7 | Test zum Reaktionsgleichgewicht behauptete, die Summe **aller** Knotenkraefte sei die aufgebrachte Last. Sie ist immer null | Test schlug fehl |
| 8 | OP-6 zu weit verallgemeinert: "Mittelpunkttest und Volumenregel sind gleichwertig" -- stimmt nur bei gut aufgeloester Geometrie | Gegenprobe bei grober Voxelkante |
| 9 | Biegevergleich: abgeleitete Elementzahl ergab 20x20 statt 10x10 mm Querschnitt, sechzehnfach steifer | Zahl sprang unplausibel |
| 10 | Angenommen, ein halber Kranz breche die Momentenformel. Tut er nicht -- ebene Mengen sind exakt | Test schlug fehl |
| 11 | Auswahl Quader als achsparalleler Kasten -- nach der Drehung ins Druckkoordinatensystem nicht mehr achsparallel | beim Schreiben des Lesers aufgefallen |
| 12 | Test suchte "Filter", in der Meldung steht "Ueberhangfilter" mit kleinem f | Test schlug fehl |
| 13 | Fortschritt aus dem Gedaechtnis gemeldet, zwei von fuenf offenen Punkten genannt | **Der Nutzer hat es bemerkt** |
| 14 | Ersetzungsskript: `_zahl(` -> `zahl(` lief vor `_positive_zahl(` und machte daraus `_positivezahl(` | ruff |
| 15 | Bei `core/problem.py` zuerst den Code geschrieben, dann die Tests -- das Konzept verlangt die andere Reihenfolge | selbst bemerkt |

### Was ich daraus mitnehme

1. **Eine Zahl, die gut aussieht, ist noch kein Ergebnis.** Fehler 4 haette ich
   fast weitergegeben. Jede Messung braucht eine Probe, die **unabhaengig** von
   dem ist, was gemessen wird: echtes Residuum statt Loesermeldung,
   Gleichgewicht statt Konvergenzmeldung.
2. **Behauptungen in Tests herleiten, nicht annehmen.** Fehler 7 und 10 waren
   beide Tests, die etwas Falsches behaupteten. Ein Test, der eine Physikaussage
   trifft, braucht die Herleitung im Kommentar -- dann faellt sie beim
   Hinschreiben auf.
3. **Abgeleitete Groessen muessen aufgehen.** Fehler 9: Wenn eine Elementzahl
   aus einer Kantenlaenge folgt, pruefen, dass die Abmessung stimmt. Sonst
   rechnet man unbemerkt ein anderes Bauteil.
4. **Nicht verallgemeinern, was in drei Faellen gemessen wurde.** Fehler 8.
   Besser: den Geltungsbereich benennen und den Gegenfall suchen.
5. **Nichts voraussetzen, was die Umgebung mitbringt.** Fehler 3: kein
   `CONDA_PREFIX`, kein aktiviertes conda, kein Suchpfad. Das gilt doppelt,
   weil das Programm spaeter gepackt weitergegeben werden soll.
6. **Fortschritt aus diesem Dokument melden, nicht aus dem Kopf.** Fehler 13.
7. **Tests zuerst.** Fehler 15.

---

## Verbesserungen, die ich vorgemerkt habe

Nichts davon ist gerade dran; es soll nur nicht verloren gehen.

| Was | Wann | Warum |
|---|---|---|
| Momentenverteilung als Ausgleichsproblem mit sechs Nebenbedingungen statt der geschlossenen Formel | wenn eine raeumlich schiefe Auswahl gebraucht wird | traefe jede Knotenmenge exakt, naeher an RBE3 |
| Punkt-in-Koerper schneller machen (Strahl je Gitterlinie statt je Punkt, wie pyMOTOs `voxelize`) | wenn die Voxelisierung stoert | derzeit rund 6.000 Punkte je Sekunde; bei 150.000 Voxeln und feinem Netz Minuten |
| Filter matrixfrei ueber `FilterConv` | M2 | OP-3, rund 300 MB fuer die Filtermatrix bei 150.000 Elementen |
| Regressionstest ueber ein abgelegtes Referenzfeld statt ueber einen Hash | wenn der erste Regressionstest kommt | OP-4, bitgenaue Hashes sind nicht stabil |
| Gmsh als Programm statt als Modul aufrufen | **vor M3** | GPL: als Modul im selben Prozess faerbt die Lizenz ab |
| Beulanalyse als Eigenwertproblem in scikit-fem | M6, falls gebraucht | `*BUCKLE` entfaellt mit CalculiX als Normalweg |
| Auslieferung: signiertes Paket | nach M8 | OP-7; das Programm soll auf anderen Rechnern laufen |

---

## Laufende Kennzahlen

Stand 03.10.2026, nach dem Aufbauschritt:

- 292 Tests, alle gruen; Laufzeit rund 40 s
- ruff sauber (`check` und `format`)
- 24 Umgebungspruefungen bestanden
