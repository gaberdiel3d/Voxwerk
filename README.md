# Strukturoptimierer

3D-Topologieoptimierung (SIMP) fuer FDM-Bauteile mit anisotropem Material.
Eigenstaendiges Python-Programm, kein CAD-Plugin.

**Verbindliche Quelle ist [docs/konzept.md](docs/konzept.md).**
Die Projektanweisungen fuer den Code-Assistenten stehen in [CLAUDE.md](CLAUDE.md).

## Stand

**M7 abgeschlossen.** Der Weg von der Konfigurationsdatei bis zum STL und
zum Bericht laeuft durch, und es gibt Kommandozeilenbefehle dafuer (siehe
"Ein Bauteil rechnen").

Die Festigkeit ist **Teil der Optimierung**: Je Lastfall eine Bedingung aus
der geglaetteten P-Norm des Versagensindex, mit adjungierter Loesung und
adaptiver Normierung, und MMA rechnet mit Volumen- und
Festigkeitsbedingungen. Danach der Nachweis am binarisierten Ergebnis mit
niedrigem, mittlerem und hohem Materialwert; er entscheidet. Haelt er nicht,
rechnet das Programm bis zu dreimal mit geringerer Gewichtsreduktion neu und
**schlaegt** die hoechste vor, die haelt -- das Ziel der Konfiguration wird
nie still geaendert.

Gemessen an einem Kragarm mit 11 532 Elementen senkt die Bedingung den
Nachweisindex von 1,036 auf 0,966 -- von "haelt nicht" auf "haelt" -- und
kostet 2,4 Prozent Steifigkeit.

**Die Druckausrichtung schlaegt das Programm vor** (Befehl `ausrichtung`):
Es rechnet die vom Nutzer genannten Richtungen kurz durch -- je eine lineare
Loesung am vollen Bauraum -- und ordnet sie nach dem Versagensindex zwischen
den Schichten. Gewaehlt wird nie eine Richtung, die der Nutzer nicht genannt
hat, und die Konfiguration wird nicht umgeschrieben. An drei Teilen
nachgerechnet traf die Vorhersage dreimal von dreimal; **der Abstand sagt
dabei nichts darueber, wie viel besser das Ergebnis wird**, und die Ausgabe
sagt das dazu.

Was fehlt, fehlt sichtbar. Derselbe Satz steht in der Kommandozeile und wird
am Ende jedes Laufs ausgegeben; ein Test haelt beide Stellen zusammen:

> Der Nachweis am geglaetteten Tetraedernetz laeuft nicht aus diesem Programm
> heraus. Gebaut und gemessen ist er -- Nachgiebigkeit, Volumen und seit dem
> 18.10.2026 auch die Festigkeit --, aber als Bibliotheksfunktion fuer Tests
> und Spikes, nicht als Schritt dieses Ablaufs. Was Sie hier sehen, ist also
> mit demselben Verfahren geprueft, mit dem gerechnet wurde; Diskretisierung
> und Glaettung sind damit nicht bestaetigt. Zur Groessenordnung: Am Zugstab
> lag die Auslastung auf dem Netz 12,5 Prozent **hoeher** als auf dem
> Voxelmodell.

Kein Meilenstein beansprucht diese Arbeit; sie steht als Luecke in
`docs/arbeitsstand.md`, wo auch der genaue Stand gefuehrt wird.

| Spike aus M0 | Stand |
|---|---|
| A Loeser | **gelaufen**: AMG mit Starrkoerpermoden gewinnt, 18 s bei 153.600 Elementen |
| C CalculiX und orthotropes Material | **bestanden**, Abweichung 0,0000 % (Grenze 1 %) |
| D Netz | **bestanden**, Netz wasserdicht, Bohrung nach Boolean 6,0042 mm bei 6,000 mm Soll |
| E pyMOTO als Geruest | **bestanden**, feste und leere Zonen gehen, Gradiententest 0/178 ausserhalb der Toleranz |

Messwerte und offene Punkte: [docs/befunde.md](docs/befunde.md).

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
| M8 Oberflaeche | offen |

Mit M1 laeuft der Weg von der Konfigurationsdatei bis zur geloesten
Verschiebung: Geometrie einlesen, ins Druckkoordinatensystem drehen,
voxelisieren, Auswahlobjekte in Zonen, Lager und Lasten uebersetzen, loesen.

Mit M2 kommt die Optimierung dazu: anisotroper Dichtefilter, Heaviside-Projektion
mit Fortsetzung, MMA und OC unter der Volumenbedingung, Protokoll und
Checkpoints. Der Dichtefilter laeuft als Faltung statt als Matrix und braucht
damit 28 MB statt 255 MB bei 153.600 Elementen.

Mit M3 wird aus dem Dichtefeld ein druckbares Teil: Isoflaeche, Glaettung,
Bohrungen aus dem CAD wieder einsetzen, STL. Dazu der Nachweis auf einem
Tetraedernetz mit scikit-fem, der die Steifigkeit des fertigen Netzes gegen
das Voxelmodell stellt, die Pruefung des Mindestdurchmessers je Schicht und
der Bericht.

Mit M4 rechnet der Kern mit transversal isotropem Material um die
Druckrichtung, mit M5 kommen der Ueberhangfilter nach Langelaar samt einem
eigenen Brueckenterm und die Pruefung am fertigen Netz hinzu. Der Filter ist
gegen den Volltext der Quelle und bitgenau gegen pyMOTO geprueft.

**Gmsh laeuft als eigenes Programm, nicht als Modul** -- sonst faerbt seine
GPL auf das ganze Programm ab. Ein Test prueft das am Syntaxbaum.

Arbeitsstand und offene Punkte: [docs/arbeitsstand.md](docs/arbeitsstand.md).

## Ein Bauteil rechnen

Eine Aufgabe steht in einer YAML-Datei; ein Beispiel mit Erklaerungen ist
[examples/beispiel_konfiguration.yaml](examples/beispiel_konfiguration.yaml).
Danach zwei Befehle:

```powershell
# Konfiguration und Aufbau pruefen, ohne zu rechnen -- Sekunden statt Minuten.
python -m strukturoptimierer pruefe examples/test1_kragarm.yaml

# Den ganzen Weg: rechnen, STL schreiben, Bericht schreiben.
python -m strukturoptimierer rechne examples/test1_kragarm.yaml
```

`pruefe` zeigt Gitter, Zonen, Zielmasse und die Abweichung des Voxelmodells
vom CAD-Volumen. Es faengt Tippfehler, bevor sie Rechenzeit kosten -- und es
rechnet nichts.

`rechne` rechnet den Lauf, erzeugt das Netz, prueft Bruecken, Mindestdicke
und Festigkeit und legt im Ordner `ergebnis` neben der Konfiguration ab:
`bericht.html`, `ergebnis.stl`, `dichtefeld.npz`, `verlauf.jsonl` (waehrend
des Laufs geschrieben) und eine Kopie der Konfiguration. Nuetzliche Schalter:
`--lage NAME` waehlt die Bauteillage, `--iterationen N` setzt die Obergrenze,
`--ausgabe ORDNER` das Ziel, `--still` schaltet die Zeile je Iteration ab.

**Die Festigkeit wird geprueft und mitoptimiert.** Der Bericht nennt die
Auslastung als Bereich ueber die drei Materialwerte, den Ort der hoechsten
Auslastung und die fuehrende Mode. In der Schleife laeuft je Lastfall eine
Festigkeitsbedingung mit; ist sie beim bestellten Volumen nicht einzuhalten,
wird der Lauf **verworfen** und ohne Bedingung neu gerechnet -- ein Entwurf
unter einer unerfuellbaren Bedingung ist gemessen schlechter als gar keine
(Nachweisindex 14,655 gegen 1,224). Bei einer Ueberschreitung schlaegt das
Programm danach eine geringere Gewichtsreduktion vor, rechnet sie mit
Warmstart nach und legt sie als **Vorschlag** vor; das Ziel des Nutzers wird
nicht still geaendert. `--keine-nachrechnung` schaltet das ab.

Fuer den unabhaengigen Nachweis am fertigen Netz (Tetraedernetz, CalculiX)
gibt es `validation/` -- er gehoert nicht zum Lauf, sondern wird eigens
gerechnet.

## Umgebung einrichten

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

**Der Tausch ist kein Schoenheitsfehler, sondern noetig:** Auf dem Zielrechner
laeuft Smart App Control und blockiert mehrere von conda-forge gebaute
Binaerdateien, darunter die, an der numpy, scipy und `ccx.exe` haengen.
Ursache, Messungen und Abhilfe stehen in [docs/umgebung.md](docs/umgebung.md).
Vor dem Aufnehmen neuer Abhaengigkeiten dort nachlesen.

Umgebung jederzeit nachpruefen:

```powershell
python spikes/umgebung_pruefen.py
```

## Tests

```powershell
python -m pytest
```
