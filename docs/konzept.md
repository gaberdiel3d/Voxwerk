# 3D-Topologieoptimierer für den 3D-Druck – Konzept

Sep 30, 2026 · @Louis

Dieses Dokument ist der gültige Stand. Ziel ist reine 3D-Topologieoptimierung beliebiger Bauteile mit Dichtemethode (SIMP), mit Ergebnissen wie in deinen Beispielbildern (Stil von Fusion 360, Siemens NX oder Altair): glatte, rippenartige Kontinuumsformen, keine Fachwerke und keine Unterkategorien wie 2.5D. Belegstufen im Text: \[L\] Literatur, meist nur Kurzfassung gelesen; \[R\] eigene Rechnung oder Messung mit Annahmen; \[A\] Annahme oder Begründung.

## Ziel und Abgrenzung

Ziel ist ein glattes, druckbares Bauteil, erzeugt aus Bauraum, Lasten, Lagern, geschützten Bereichen und unabhängig nachgerechnet. Die Anwendung reicht von Winkeln und Haltern an der Wand über Drohnenrahmen bis zu Halterungen für Maschinenteile, alle als volles 3D ohne Sondermodi.

**Verfahren.** Dichtemethode (SIMP): Jedem Volumenelement wird eine Dichte zugeordnet, die Optimierung verteilt das Material so, dass die Nachgiebigkeit bei vorgegebener Masse minimal wird und die Festigkeit in jedem Lastfall hält. Welche Verfahren Altair, NX und Fusion 360 intern nutzen, ist nicht geprüft; die Beispielbilder zeigen die erwartete Ergebnisform.

**Was FDM ändert.** Druckrichtung, Überhang, Mindeststrukturgröße und die schwache Schichtfestigkeit kommen zur normalen Topologieoptimierung dazu. Die Anisotropie steckt vor allem in der Festigkeit, kaum in der Steifigkeit (Abschnitt „FDM-Physik und Material“).

**Erwartung.** Massenreduktionen von 20 % bis 70 % gelten bei Topologieoptimierung als üblich (Angabe aus dem früheren Konzept, nicht geprüft) \[A\].

Nicht im Umfang:

- Ermüdung und Ausschlag bei Schwingungen (nur die Resonanzfrequenzen werden berechnet, Abschnitt „Nachweis“); Kriechen erst in Version 2 (PLA kriecht unter Dauerlast \[A\], bis dahin Material und Sicherheitsfaktor entsprechend wählen)
- Multi-Material, Fräsrestriktionen, Mehrachsen-Druck

## Architektur

Eigenständiges Python-Programm, kein CAD-Plugin; die Geometrie kommt als STEP aus Fusion, FreeCAD oder SolidWorks. Die Konfigurationsdatei mit Versionsnummer ist das Dateiformat, die spätere GUI schreibt und liest sie nur. Damit ist der Kern ohne Oberfläche testbar und jeder Lauf reproduzierbar.

- `core`: Datenmodell (Entwurfsraum, Zonen, Lasten, Lager, Lastfälle, Ergebnisse), Einheiten
- `config`: Konfigurations- und Materialdateien lesen und prüfen
- `material`: Konstitutivmatrix und Versagensindex; eine Quelle für Optimierung und Nachweis
- `geometry_in`: STEP oder STL laden, Auswahlobjekte in Zonen, Lager und Lasten übersetzen, ins Druckkoordinatensystem drehen, voxelisieren
- `fem`: Hexaeder-FE auf dem Voxelgitter, Löser, Lasteinleitung
- `design`: Dichtefilter, Projektion, Zonenmaske
- `manufacturing`: Überhangfilter, Brückenprüfung am Netz, Messung des Mindestdurchmessers
- `optimize`: Funktionale, MMA (OC als Vergleich), Optimierungsschleife
- `strength`: Spannungen, Versagensindex, Festigkeitsbedingung (P-Norm, Adjungierte), Prüfung und Vorschlag
- `postprocess`: Isofläche, Glättung, Bohrungen einsetzen, STL
- `validation` (fTetWild, CalculiX, STEP-Einlesen über OCP; kein Gmsh im Produkt), `report`, `ui` (Oberfläche, `ui/qt`)

**Einheiten** intern mm-t-s-N-MPa (Dichte in t/mm³), Eingabe beliebig über `pint`.

**Externe Bausteine.** NumPy und SciPy; pyMOTO als Gerüst (MMA, OC, Dichtefilter, Überhangfilter als Referenz); MMA aus pyMOTO (MIT) ist der Optimierer der Engine, `mmapy` (GPL-3) dient nur als Vergleich; CalculiX 2.23 nur für den Nachweis; Gmsh; PyVista; für STEP und Booleans OpenCASCADE und manifold3d; für die Schichtprüfung shapely. pythonocc wird offiziell nur über conda-forge verteilt, inoffizielle pip-Wheels sind experimentell; OCP (CadQuery) hat PyPI-Wheels mit Python-Versionsgrenzen \[L\]. Zielsystem ist Windows (win-64). Auf conda-forge gibt es dafür CalculiX 2.23, Gmsh 4.15 und pythonocc-core 7.9 \[L\]. Vorschlag: eine conda-Umgebung aus conda-forge für alles, Test in M0. Unter Windows ungeprüft sind pyMOTO mit PyPardiso (braucht die MKL-Bibliothek), manifold3d und der Aufruf der CalculiX-Programmdatei (Name und Ort im conda-Ordner; Spike C prüft das). *Stand 01.11.2026:* STEP liest allein OCP (`cadquery-ocp-novtk` aus PyPI, `validation/occ_step.py`); pythonocc und Gmsh sind nicht mehr im Produkt. Gmsh (GPL-2+) dient nur noch den Spikes als Vergleich (Extra `vergleich`, `spikes/gmsh_adapter.py`); wo es unten in Meilensteinen und Anleitungen steht, ist das historisch.

**Unabhängigkeit des Nachweises.** Das eigene Voxel-FE hat Treppenränder, der Nachweis läuft auf einem glatten Tetraedernetz in CalculiX. Beide nutzen dasselbe Festigkeitsmodell. Der Nachweis prüft damit Diskretisierung und Glättung, nicht das Festigkeitsmodell; das prüft nur ein Versuch am gedruckten Teil; den macht der Nutzer bei Bedarf selbst, das Programm verlangt ihn nicht.

## Werkzeugwahl: Wie andere es machen

Es gibt mehrere offene Projekte, die denselben Kern lösen (SIMP, Filter, Optimierer). Wir bauen nicht nach, was dort fertig ist, und schreiben nur das selbst, was für FDM, geschützte Zonen und Nutzerführung fehlt. Alle Aussagen unten stammen aus Projektbeschreibungen, nicht aus eigenen Läufen.

| Projekt | Prinzip | Folgerung für uns |
| --- | --- | --- |
| pyMOTO (MIT, TU Delft, Version 2.0.1, getestet) | Module und Signale; Sensitivitäten werden per Rückwärtsableitung automatisch verkettet; 2D und 3D; OC, MMA, GCMMA; Dichtefilter, FE-Aufbau, Löser; Überhangfilter nach Langelaar | Gerüst für Dichtekette und Optimierer. Unsere `DesignChain` ist genau dieses Prinzip. |
| torch-fem (MIT) | GPU-fähig, differenzierbar durch den ganzen FE-Löser; 3D-Hexaeder und -Tetraeder; orthotrope Elastizität eingebaut; MMA-Beispiele, darunter ein 3D-Halter und Topologie mit Faserorientierung | Alternative, wenn eine NVIDIA-GPU vorhanden ist oder die Festigkeitsbedingung per Autodiff gerechnet werden soll. |
| FEniTop (FEniCSx) | Ein Eingabeskript plus sechs austauschbare Module; MPI-parallel; strukturierte und unstrukturierte Netze; automatische Glättung und STL-Export | Vorbild für die Modulaufteilung und den Export. Die FEniCSx-Installation ist vermutlich aufwendig \[A\]. |
| PyTopo3D | Einfaches 3D-SIMP; Bauraum und Hindernisse aus STL über eine Voxelgröße; STL-Export mit Laplace-Glättung | Referenz für STL-Eingabe und einen minimalen Lauf. |
| xeltofab (MIT) | Pipeline Schwelle, Morphologie, Marching Cubes (scikit-image), Taubin-Glättung (trimesh) zu druckfertigen Netzen | Vorbild für unsere Nachbearbeitung. |

**Entscheidung (Vorschlag): pyMOTO als Gerüst, eigene Module darum herum.** Selbst geschrieben werden Voxelisierung mit Zonen, das orthotrope Elementgesetz, die Lasteinleitung über verteilte Knotenkräfte, der schichtweise Überhangfilter (pyMOTO nur als Referenz; bis 30.11.2026 mit Brückenterm), die Festigkeitsbedingung und -prüfung, die Druckausrichtung, die Nachbearbeitung und der Nachweis. Gründe: MIT-Lizenz, die modulare Struktur passt zu unserer Schichtung, Optimierer und Überhangfilter sind vorhanden, reines NumPy und SciPy ohne GPU. Risiken: Die Entwickler nennen SciPys LU-Löser langsam und empfehlen PyPardiso (braucht die MKL-Bibliothek); eigene orthotrope Elementmatrizen lassen sich einhängen (vorab geprüft, siehe unten); ob feste und leere Zonen sauber gehen, ist ungeprüft. Spike E in M0 klärt den Rest. Fallback ist torch-fem (mit GPU) oder ein eigener Kern nach dem Abschnitt „Code-Architektur“. Vorab geprüft (Spike E, Teil 1, in pyMOTO 2.0.1): Die Funktion \`AssembleGeneral\` nimmt eine eigene Elementmatrix an. Mit unserer orthotropen 24×24-Matrix und denselben Dichten stimmt die Steifigkeitsmatrix bis auf Rundungsfehler mit einer unabhängigen Assemblierung überein, und Knoten- und Elementnummerierung sind identisch \[R\]. Die pyMOTO-Nummerierung: Knoten und Elemente x am schnellsten, dann y, dann z; lokale Hexaeder-Knoten in derselben Reihenfolge.

**Was andere zusätzlich vorleben:**

- Eine Modulkette mit automatisch verketteten Ableitungen statt einer von Hand hergeleiteten Gesamt-Sensitivität.
- Ein Eingabeskript und austauschbare Module statt eines festen Programmablaufs.
- Nachbearbeitung als eigene Pipeline: Schwelle, Glättung des Feldes, Marching Cubes, Taubin-Glättung (weniger Schrumpfung als Laplace-Glättung), Netzreparatur mit pymeshfix \[L\].
- Der Bauraum kommt aus einer STL-Datei, die Voxelgröße ist ein Parameter.
- Bekannte Referenzfälle (MBB-Balken, Halter) dienen als Tests.

Kein offenes Projekt, das ich gefunden habe, verbindet FDM-Festigkeit, Überhangfilter, geschützte Zonen und Nachweis. Das bleibt unsere Eigenleistung; die Suche war nicht erschöpfend.

### Weitere Verfahren und Grundlagen im Überblick

| Verfahren oder Baustein | Idee | Einschätzung für uns |
| --- | --- | --- |
| SIMP (Dichtemethode) | Dichte je Element, Strafexponent, Filter | Gehört laut Übersichtsarbeit zu den am weitesten verbreiteten Verfahren \[L\]. **Kern.** |
| BESO und ESO | Elemente werden schrittweise entfernt oder hinzugefügt | Harte BESO-Varianten konvergieren laut Vergleichsstudie nicht \[L\]; kein Vorteil gegenüber SIMP erkennbar \[A\]. |
| Level-Set | Rand als Nullniveau einer Funktion; saubere Ränder ohne Graubereich | Mehr Aufwand, weniger fertige Bibliotheken \[A\]. Möglicher späterer Ersatz, falls Glättung Probleme macht. |
| Topologische Ableitung, Phasenfeld, VARTOP | weitere Verfahrensfamilien aus Vergleichsstudien | Keine fertigen Baukästen gefunden. |
| MMC und MMV | Geometrie aus beweglichen Komponenten, MMA als Optimierer | Explizit und passend zu Mindestgrößen, aber weniger freie Formen; Ergebnis hängt laut Quelle von erfahrungsbasierten Parametern ab \[L\]. |
| Maschinelles Lernen (CNN, GAN, DL4TO) | Netze sagen Ergebnisse voraus oder beschleunigen SIMP | Braucht Trainingsdaten; ich habe keinen Beleg für anisotrope FDM-Festigkeit gefunden. Nur Forschungsrand \[A\]. |
| Differenzierbare FE-Codes (JAX-FEM, FEAX, torch-fem) | Gradienten per Autodiff, GPU-fähig | Interessant für die Festigkeitsbedingung (M6), falls die Ableitungen von Hand zu fehleranfällig werden \[A\]. |
| GPU, matrixfrei, Multigrid (GPUTopOpt in Julia mit CUDA; PETSc-Umsetzung) | sehr große Probleme | Braucht NVIDIA-GPU und Julia oder C++ statt Python \[L\]. |
| Unstrukturierte Netze in Python (Scikit-Topt, Dezember 2025; FEniTop) | Tetraeder, Bohrungen genau abgebildet, scikit-fem und PyAMG | Der Überhangfilter braucht strukturierte Schichten \[A\]. Scikit-Topt kennt nur OC und eine Variante davon. |

**FE-Löser für den Nachweis:** CalculiX (2.23 vom Oktober 2025, jährliche Releases) bleibt die Wahl. Code\_Aster, Elmer und FEniCSx kenne ich als Alternativen, geprüft habe ich sie hier nicht.

**Folgerung:** Der Kern bleibt SIMP auf dem Voxelgitter. Beobachten wir: Autodiff-FE für die Festigkeitsbedingung und unstrukturierte Netze, falls die Treppenränder an Bohrungen stören. Scikit-Topt ist das neueste Projekt, das ich gefunden habe (Dezember 2025), und taugt als Vergleichsprojekt.

## Code-Architektur und Schnittstellen

Der Aufbau trennt, was sich ändern darf (Löser, Filter, Optimierer, Material), von dem, was fest bleibt (Datenmodell, Ablauf). Die Numerik besteht aus reinen Funktionen ohne globalen Zustand; Außenwelt (STEP, CalculiX, Gmsh, GUI) hängt über Adapter am Rand und enthält keine Rechenlogik.

### Datenfluss

Konfiguration → `Problem` → `Discretization` → `FEOperator` → `DesignChain` → `Functionals` → `Optimizer` → `Result` → Nachbearbeitung → Geometrie → Nachweis → Bericht.

- **`Problem`:** unveränderlich und validiert; Bauraum, Zonen, Lasten, Lager, Material und Drucker im Druckkoordinatensystem und in internen Einheiten. Hier bricht der Lauf ab, wenn Angaben widersprüchlich sind.
- **`Discretization`:** Gitter, Elementklassen (aktiv; fest vorgegeben für geschützte Zonen; leer), gesperrte Freiheitsgrade, Lastvektoren. Alle Indexlisten entstehen hier, einmal.
- **`FEOperator`:** `assemble(`scale), factorize(K`)`, `element_energy(u)`. Die Matrix wird aus einem festen Nichtnullmuster und einem neuen Wertevektor gebildet.
- **`DesignChain`:** Liste von Stufen (Dichtefilter, Projektion, Überhangfilter, Maske für feste und leere Elemente), jede mit `forward(x)` und `backward(y, g)`.
- **`Functionals`:** Nachgiebigkeit, Volumen, Verformung an einem Punkt, Festigkeits-Aggregat, jedes mit `value` und `gradient`.
- **`Result`:** Dichtefeld, Verlauf je Iteration, Konfigurations-Hash, Versionen der Bibliotheken.

### Austauschbare Schnittstellen

- **`LinearSolver`:** `factorize(K)` und `solve(rhs)`. Implementierungen: direkter Sparse-Löser, vorkonditioniertes CG, Multigrid, später GPU. Die Wahl richtet sich nach Größe und Speicher; was auf deinem Rechner gewinnt, entscheidet M0.
- **`DesignStage`:** siehe oben. Neue Filter ändern nichts am Rest.
- **`Optimizer`:** `update(x, Werte, Gradienten, Bedingungen)`. OC und MMA teilen sich die Schnittstelle.
- **`MaterialModel`:** liefert Konstitutivmatrix und Versagensindex; Optimierung und Nachweis rufen dieselbe Funktion.

### Regeln für die Numerik

- Felder sind `float64`-Arrays; Schleifen über Elemente werden vektorisiert. Indexlisten und Nichtnullmuster werden einmal aufgebaut.
- Mehrere Lastfälle teilen sich Faktorisierung oder Vorkonditionierer.
- Vor jedem Lauf schätzt ein Planer Elementzahl, Freiheitsgrade, Speicher und Zeit; die Zeitschätzung wird aus einem kurzen Kalibrierlauf auf dem Rechner abgeleitet, nicht aus Annahmen.
- **Exakte CAD-Körper und STEP-Export.** Jeder geschützte Bereich (Hohlzylinder, Hohlkegel, Quader, auch der Quader aus einem Offset) kommt bei einem STEP-Bauteil als exakter Körper aus dem Original zurück: ausgeschnitten, nicht aus den Voxeln rekonstruiert (Voxelzonen füllten bei 2 mm Voxeln 88,5 bis 92,6 % der Zone, exakte 99,99 %). Der STL-Export vereinigt alles zu einem Netzkörper. Der **STEP-Export** läuft nur auf Wunsch (`export-step`, Menüpunkt): optimiertes Netz minus um 0,05 mm eingerückte Zonen (Programmkonstante `EINRUECKUNG_MM`, Überlappung gegen Randfehler des Boolean), facettierter B-Rep, Fuse mit den exakten Zonen, Common mit dem exakten Original, geschrieben als ein gültiger Körper mit exakten Zylinder- und Ebenenflächen (gemessen: 43 s und 54,7 MB bei 24.000 Dreiecken). Sehnenfehler der exakten Körper im Netz 0,01 mm (`SEHNENFEHLER_MM`). Gilt nur für STEP-Bauteile; bei STL bleiben die Voxelzonen. **Nahtreste** (27.11.2026): Stoßen zwei exakte Zonen mit einer Fläche aneinander (Bohrungsring und Senkungsschale), liegen ihre Sehnen am Rand nicht aufeinander, und das Vereinigen lässt flache geschlossene Schalen ohne Dicke stehen (Wandwinkel2: zwei Schalen von 0,2 × 0,1 × 0 mm, zusammen 5·10⁻⁸ mm³). Nach dem Wiedereinsetzen wird jede Schale mit negativem Volumen entfernt, deren mittlere Dicke (Volumen durch Fläche) unter 1 µm liegt (Programmkonstante `NAHTREST_DICKE_MM`; bei einer Kugel entspricht das 3 µm Radius). Echte Hohlräume bleiben und werden gemeldet.
- **Auflösung des STEP-Exports.** Vor dem Export wird das optimierte Netz vereinfacht (quadratische Fehlermetrik, `vereinfachen.py`), solange die größte gemessene Abweichung höchstens `AUFLOESUNG_STANDARD_MM` = 0,05 mm beträgt (wählbar im Fenster und mit `export-step --aufloesung`; 0 = volle Auflösung). Gemessen am 0,8-mm-Ergebnis: 139.974 auf 25.414 Dreiecke, Abweichung 0,039 mm, Export 57 s statt 228 s, 65 MB statt 290 MB. Die Abweichung wird an einer Stichprobe gemessen \[A\].
- **Ebenen als CAD-Flächen.** Im STEP-Export werden Dreiecke, die in einer Ebene liegen, zu **einer** CAD-Fläche (mit Löchern): Gebiete aus Dreiecken mit Nachbarwinkel unter 1 Grad (`EBENEN_WINKEL_GRAD`), Knotenabweichung unter 0,05 mm (`EBENEN_TOLERANZ_MM`) und mindestens 10 mm² (`EBENEN_MINDESTFLAECHE_MM2`); die Knoten werden dazu exakt in die Ebene gerückt (höchstens `EBENEN_MAX_VERSCHIEBUNG_MM` = 0,1 mm; Gebiete, die sich an einem Knoten nicht vertragen, bleiben Dreiecke). Schaltbar mit `export-step --keine-ebenen`; scheitert der Körper, fällt der Export auf Dreiecke zurück. Zylinder werden nicht erkannt (gemessen: praktisch keine in der Freiformoberfläche). Berühren sich Gebiete mit fast gleicher Ebene (unter 3 Grad), teilen sie sich eine Ebene; bei einem Konflikt an einem Knoten fällt das kleinste Gebiet heraus. Gemessen am 0,8-mm-Ergebnis: 54,8 % der Oberfläche werden gültige Ebenen, 183 Gebiete wurden im Export zu Flächen.
- **Mehrkern im Löser.** Das Matrix-Vektor-Produkt der Stufen mit mehr als 100.000 Zeilen (Konstante `THREAD_SCHWELLE`) rechnet in vier Zeilenblöcken auf Threads (`THREADS = 4`); bitgleich zum seriellen Produkt, gemessen 11 % kürzere Iteration bei 1 mm in der späten Phase. Keine neue Abhängigkeit.
- **Speicherbegrenzer.** Aus der Elementzahl schätzt das Programm die Spitze der Optimierung samt Strebenrunden und Festigkeitsprüfung (0,8 GB Grundbedarf plus 3,2 GB je Million Elemente; gemessen am 30.12.2026 an fünf ganzen Läufen von 0,32 bis 2,68 Millionen Elementen: 1,54 bis 5,68 GB) und des ganzen Laufs (größere der beiden Phasen Optimierung und Nachweis, plus 0,2 mal die Optimierung). Der Nachweis folgt seit dem 23.11.2026 der Tetraederzahl: rund 11 mal V durch k hoch 3 Tetraeder, mit V dem geschätzten Volumen des fertigen Bauteils (aktive Elemente mal verbleibender Anteil plus feste Elemente, mal Voxelkante hoch 3) und k = max(Voxelkante, 2 mm), und seit dem 30.12.2026 1,5 GB Grundbedarf plus 11 kB je Tetraeder (10 bis 11 Tetraeder je V durch k hoch 3 gemessen an vier Bauteilen, dünne oder kleine Teile 9 bis 17 \[A\]; der belegte Arbeitsspeicher gemessen an sechs Netzen von 108.106 bis 930.690 Tetraedern: 2,3 bis 9,3 GB \[A\]; bis dahin galten 2,5 GB plus 18 kB nach zugesagtem Speicher). Ist das Volumen nicht bekannt, gilt der feste Ansatz 10,5 GB. Das Programm vergleicht die Schätzung mit dem freien Speicher (Faktor 1,15). Passt die Optimierung nicht, bricht der Lauf vor dem Start mit einer Meldung ab (`--speicher-ignorieren` rechnet trotzdem); passt nur der Nachweis nicht, warnt das Programm. Die Koeffizienten stammen von fünf Bauteilen \[A\] und von kurzen Läufen bzw. einem ganzen Lauf; ein unbekannter freier Speicher (nicht Windows) wird gemeldet, nicht geraten.
- **Streben unter Startinseln** (Nutzerentscheidungen 01.12.2026, `postprocess/streben.py`, Ablauf in `projekt._streben_nachoptimieren`; interne Programmkonstanten `STREBE_ZUSCHLAG_VOXEL` = 1, `STREBE_RASTERZUSCHLAG_VOXEL` = 1, `STREBE_KEGEL` = 0,1, `KERN_SPITZE_MM` = 0,4, `KERN_GABEL_MM` = 0,9, `KERN_FUSS_MM` = 1,2, `KERN_JE_LAENGE_MM` = 0,8, `KERN_LAENGE_VON_BIS_MM` = 8 bis 28, `KERN_JE_AST_MM` = 0,5, `KERN_HOECHSTENS_MM` = 4,7, `KERN_MESSABZUG_MM` = 0,25, `KERN_GERADEAUS_VOXEL` = 8, `STREBEN_NACHITERATIONEN` = 20, `STREBEN_RUNDEN` = 3, `FUSS_KANDIDATEN` = 30, `STREBEN_ZUSAMMENFUEHREN` = 3, `STREBE_AST_ABSTAND` = 2, `SCHNITT_VERSATZ_MM` = 0,0001, alle \[A\]). Nach der Optimierung, vor der Nachbearbeitung, in höchstens drei Runden; abgebrochen wird, sobald eine Runde keinen neuen Kern festlegt oder dieselben Streben wiederholt: (1) vorab ein Netz ohne CAD; daran die **Startinseln in Druckschichten** wie im Slicer -- Gebiete eines Schnitts, die den um h\_s · tan θ\_w erweiterten Schnitt darunter nicht berühren --, auf das Voxelgitter zurückgeführt. (2) Je Insel, **von unten nach oben**, das nächste Material im **Kegel des Überhangwinkels** nach unten, auch eine schon geplante Strebe (**Verzweigung**); in der höchsten Lage mit Treffer der nächste Punkt, an dem der ganze Strebenquerschnitt auf **getragenem** Grund steht (mit der Bettlage verbunden; eine selbst schwebende Platte zählt nicht), mit runder Reichweite h · tan θ. Ist der Weg versperrt, werden bis zu 30 weitere Fußpunkte geprüft; ein Fuß braucht um seinen Querschnitt einen Voxel Rand zu leeren Zellen (Fontblock: sonst lagen alle 30 Füße der letzten Insel in einem Streifen an der Außenwand). Als leer zählt dabei nur, was ab der Bettlage aufwärts liegt; die leeren Gitterlagen unter dem Bett sind kein Hindernis (behoben 27.12.2026). Oben setzt die Strebe an der Insel an; liegt die Insel so nah an einem leeren Bereich, dass der Querschnitt dort nicht passt, bis einen Voxel weiter innen (der Querschnitt überlappt die Insel dann noch). **Zusammenführen** (Nutzer, 02.12.2026): Zwei Inseln auf ähnlicher Höhe (Höhenunterschied · tan θ höchstens der halbe Abstand), deren Ansatzpunkte waagerecht höchstens drei Strebendurchmesser auseinanderliegen, bekommen einen gemeinsamen Stamm bis zum höchsten Punkt, den beide im Kegel erreichen, und von dort je einen Arm (Y wie bei Baumstützen); der Stamm wird über diesem Punkt nicht verlängert. Nicht, wenn eine der Inseln schon höher Halt findet; findet sich kein Stamm, plant jede Insel einzeln. Gemessen (Fontblock, 7 Paare): Nachgiebigkeit am Netz 56,78 → 56,43 N·mm, statt zweier paralleler Streben, die die Glättung zu einem Band verschmilzt, ein Y. Querschnitt: **Mindestdicke plus ein Voxel**. **Nie zum Bett** (das wäre Stützmaterial, das man nicht entfernen kann) und nie durch einen leeren Bereich: Diese Inseln stehen im Bericht als „Stütze im Slicer nötig“, je Insel mit Grund (kein Material im Kegel, nicht getragen, Fuß zu schmal, Hindernis) und Ort. **Bohrungsdecken** zählen nicht (Nutzer, 02.12.2026: der Slicer überbrückt sie): Inseln, die zur Hälfte oder mehr in der oberen Hälfte eines geschützten Hohlzylinders liegen (über der Achse, innerhalb Außenradius und Länge), bekommen keine Strebe und fehlen in der Abnahme; die Unterseite eines Rings bleibt ein Überhang. Die Schichtschnitte liegen `SCHNITT_VERSATZ_MM` über der Schichtmitte: Runde CAD-Maße trafen sie sonst genau, und der Schnitt durch die Tangente einer Bohrung lieferte nur die halbe Fläche (Fontblock: 71 statt 120 mm², eine falsche Insel). Berührt sich ein Umriss trotzdem selbst, zählen alle seine Teile (`schnittflaechen`, Stücke unter `SPLITTER_MM2` = 10⁻⁶ mm² \[A\] sind Rundung; 27.12.2026); das gilt ebenso für Mindestdicke und Brückenprüfung. (3) Jede Strebe, um einen Radius verlängert (oben senkrecht in den Körper über der Insel, unten entlang der Achse ins tragende Material; ein **Ast**, dessen Fuß auf einer anderen Strebe steht, unten nicht -- er endet schon dort, wo seine Achse der des Stamms von oben kommend auf zwei fertige Radien nahe kommt, statt als Keil neben ihm bis zum Fuß zu laufen (Nutzer, 02.12.2026; Fontblock: längste Strecke neben dem Stamm 7,0 → 3,9 mm) --, und sein unteres Ende höchstens so dick wie der Stamm dort, sonst kämen Ansätze und Knoten auf der anderen Seite des Stamms heraus), bekommt einen **festen Kern** (kegelig, siehe **Dicke des Kerns**; so viel dicker gezeichnet, wie Glättung und Raster wegnehmen; Dichte 1, keine Entwurfsvariable; das Massenziel der übrigen Entwurfszellen sinkt um seine Masse, die **Gesamtmasse bleibt gleich**) und eine **freie Hülle** als Startwert (Durchmesser mindestens R\_xy, damit der Dichtefilter sie nicht gleich verwischt; nach unten je mm Länge um `STREBE_KEGEL` dicker, wie Baumstützen; der Kern hat seinen eigenen, begrenzten Kegel). **Dicke des Kerns** (Nutzer, 26.12.2026: unten dicker, oben dünner, unten nicht über 5 mm; fertige Maße): an der Spitze Mindestdicke + 0,4 mm, an einer Gabel + 0,9 mm (Stamm und Arme gleich), am Fuß + 1,2 mm, dazu bis 0,8 mm für die Länge (linear zwischen 8 und 28 mm, beim Stamm einer Gabel samt längstem Arm) und 0,5 mm je Ast (auch Äste der Äste), geplant höchstens 4,7 mm, weil der Optimierer noch etwas anlegt; eine größere Mindestdicke geht vor. Ein Ast ist unten nie dicker als sein Stamm dort. Was ein Fuß über + 1,2 mm hinaus dazubekommt, bleibt nur, wo die Lage darunter es trägt. Oben läuft der Kern geradeaus weiter, höchstens 8 Voxel, bis die Spitze ganz im Bauteil steckt, nie durch leere Zellen. Dann höchstens 20 Iterationen (gemessen 40 → 20: Fertigstellen 30,6 → 24,0 min, Nachgiebigkeit am Netz +0,05 %, gleiche Inselzahl). Der Plan der **letzten Suche** wird nicht mehr nachoptimiert: Seine Streben kommen als Kern ohne Hülle ins Feld; die Netzschwelle auf das Zielvolumen hält die Masse (Fontblock: sonst blieb eine Insel, deren Strebe schon geplant war). Der Bericht nennt unter „Vorher und nachher“ die Nachgiebigkeit nach der letzten nachoptimierten Runde. „Neu fertigstellen“ rechnet die Streben neu, weil sie von der Glättung abhängen. Der Kern sichert die Verbindung, die Hülle formt der Optimierer organisch und mit dem Kraftfluss. Gemessen ohne festen Kern (lauf\_004): Steifigkeit +0,9 %, aber 23 von 32 Inseln blieben, weil der Optimierer Streben ohne Tragwirkung wieder abbaute. Abnahme am **endgültigen** Netz (nach Glättung, Volumenabgleich und CAD-Einsetzen): die verbliebenen Startinseln mit Höhe im Bericht. Gespeichert wird das Dichtefeld nach den Streben. Gilt in den Modi „ohne“ und „minimieren“, nicht bei „unbeschränkt“, nicht isotrop. Verworfen (gemessen, Fontblock lauf\_004): Streben als Zusatzmaterial (+7,3 % Volumen); Ausgleich über die Schwelle (Nachgiebigkeit +9 %, zu dünne Fläche 0,13 → 0,37 %); feste Streben mit verkleinertem Massenziel (Nachgiebigkeit +10 %); Suche auf Voxellagen (übersah kleine Inseln des Netzes).
- **Glättung einstellbar.** Die Zahl der Taubin-Schritte steht in `experte.glaettungsschritte` (0 bis 50, ohne Angabe 10) und im Fenster; der Bericht nennt sie und ob es die Voreinstellung war. Sie ist Teil der Einstellungen der Optimierung und steht auch in der Optimierungsbibliothek (`glaettungsschritte`, ohne Angabe 10). Die Art der Glättung (keine, Taubin, NURBS wie in NX oder Solid Edge) kommt mit Stufe C nach v1. [A] Die Obergrenze 50 ist gewählt, nicht gemessen.
- **Neu fertigstellen** (Nutzerentscheidung 28.11.2026): Rundung (`experte.feldglaettung_voxel`, Schieber „Rundung“, 0 bis 3 Voxelkanten) und Taubin-Schritte wirken erst nach der Optimierung. Ein fertiger Lauf lässt sich deshalb ohne neue Optimierung neu fertigstellen (Knopf „Neu fertigstellen“, `rechne_projekt(fertigstellen_aus=...)`): Jeder Lauf legt seinen Entwurf schlank ab (`entwurf.npz`: x, Iterationszahl, Bezug, Kennung, Zustand der b1n-Umschaltung; ohne Optimiererzustand und Lösungsvektoren, deshalb mit in der Projektdatei). Neu fertigstellen rechnet keine Iteration, nur den Abschluss wie nach der letzten Iteration des alten Laufs (Verlauf, Iterationszahl und Abbruchgrund aus dem alten), danach Netz, Prüfungen und Bericht in einen neuen Lauf; das Dichtefeld ist bitgleich (Test). Erlaubt nur, wenn sich außer diesen beiden Werten nichts geändert hat (Kennung mit Aufgabenhash ohne sie); die Nachrechnung mit geringerer Reduktion entfällt. Läufe von vor dem 28.11.2026 tragen keinen Entwurf und lassen sich nur neu rechnen.
- **Glättung des Feldes** (Nutzerentscheidung 28.11.2026, `postprocess/netz.py`, interne Programmkonstante `FELDGLAETTUNG_VOXEL` = 1,5, im Bericht): Vor Schwellensuche, Hohlraumfüllung und Marching Cubes wird das Dichtefeld mit einem Gauß-Filter (Standardabweichung 1,5 Voxelkanten, am Gitterrand Randwert fortgesetzt) geglättet. Das fast binäre Feld gab Stufen an schrägen Flächen und Riefen an Streben, die Taubin allein nicht wegnimmt. Gemessen am Fontblock bei gleichem Netzvolumen: 14 Körper ohne, 1 Körper mit Glättung. **Die Auflage bleibt flach** (interne Programmkonstante `AUFLAGE_BAND` = 2, im Bericht): Die unterste Materialschicht bleibt ungeglättet, darüber wird die Glättung über 2 Filterbreiten eingeblendet. Rundum geglättet hob sich die Auflage vom Bett, und die ersten Schichten wurden Überhang (Welle 0 auf 3, Wippe 1 auf 3 beanstandete Brücken); mit dem Band wie ohne Glättung. **Örtliche Schwelle bei starker Glättung** (Nutzerentscheidung 31.12.2026, interne Programmkonstanten `ORTSSCHWELLE_AB_VOXEL` = 1,5, `ORTSSCHWELLE_RUNDEN` = 2, `ORTSSCHWELLE_MIN_STEIGUNG` = 0,15, `GLAETTUNG_RUECKFALL_VOXEL` = 1,5, 1 und 0,5): Der Filter mischt dünnen Stellen Luft bei; ein runder Stab vom Halbmesser R behält in der Mitte 1 − exp(−R²/2σ²) und verschwände bei der Schwelle 0,5 ab R < 1,18 σ. Über 1,5 Voxelkanten wird das geglättete Feld g deshalb zu 0,5 + (g − t)/n: t ist der mittlere Wert von g auf der Oberfläche des ungeglätteten Felds in der Umgebung (Gauß-Gewicht der Breite σ), n die mittlere Steigung dort, bezogen auf eine ebene Fläche. Danach wird t einmal nachgeführt. Die Oberfläche bleibt so im Mittel liegen, auch an Spalten; Voxelstufen mitteln sich heraus. Bis 1,5 bleibt der reine Gauß-Filter. Danach wird entlang der Mittellinie des Materials geprüft, ob eine Verbindung gerissen ist; dann wird das ganze Feld schwächer geglättet, und bleibt ein Riss, steht eine Warnung im Bericht. \[A\] Die Werte sind gewählt. Die Schwelle trifft weiter das Zielvolumen; Bohrungen und geschützte Zonen werden danach exakt aus dem CAD eingesetzt. \[A\] Der Wert 1,5 ist nach Bildern gewählt; seine Wirkung auf Mindestdicke, Brücken und Nachweis wird gemessen (Arbeitsstand).
- **Spannungsansichten.** Von Mises in MPa je Element, ohne Verformung, Hüllkurve über die Lastfälle, am Original (voll gefüllter Entwurfsraum) und am optimierten Teil mit gemeinsamer Farbskala bis zum 99,9-%-Wert des Volumens (die Spitze steht als Zahl dabei); gerechnet am Tetraedernetz des Nachweises (quadratische Tetraeder), übertragen auf das feine Ergebnisnetz, und bei fehlendem Nachweis am Voxelmodell; nur zum Ansehen (kein Festigkeitsurteil, das Material ist orthotrop). [A] Spitzen an Kanten sind bei grober Voxelkante nur grob getroffen.
- **Abdeckung von Lager und Kraft.** Der Bericht weist je Fläche aus, wie viele Angriffsknoten im Ergebnis an Material hängen (unter 90 % eine Warnung); nur Anzeige, kein automatischer Schutzring.
- **Voxelschieber bis 2,0 mm.** Die Drittelregel (Voxelkante höchstens ein Drittel der Mindestdicke) bleibt als Hinweis im Fenster und hebt die wirksame Mindestdicke auf 3 x Voxelkante an; sie sperrt den Schieber nicht mehr. Empfohlen und als Startwert vorgeschlagen wird seit 14.11.2026 ein Viertel (4 Voxel je Mindestdicke, siehe "Haken Mindestdicke"); die Rechenuntergrenze bleibt 3 Voxel.
- **Nachweis am Netz: Vergröberung mit Rückfall.** Nach der Vergröberung müssen dicht **und** ohne degenerierte Dreiecke gelten; sonst wird mit 0,85, 0,7, 0,5 der geplanten Reduktion wiederholt, zuletzt gilt das unveränderte Netz. [A] Die Faktoren sind gewählt.
- Optimierung auf grobem Gitter; Feinheit kommt aus Glättung und den exakten CAD-Teilen. Mehrfachauflösung (grob zu fein) wurde ausprobiert und entfernt (`docs/verworfen_und_nicht_gebaut.md`, A2); ihre Idee lebt als adaptive Voxel in `docs/v2.md` weiter.
- Checkpoints: Dichtefeld und Zustand werden regelmäßig gespeichert, ein Lauf lässt sich fortsetzen.
- Keine stillen Annahmen bei Nutzereingaben: Fehlende oder widersprüchliche Angaben führen zu einer klaren Meldung und zu Abbruch, nicht zu einem Standardwert. Interne Programmkonstanten sind im Konzept dokumentiert und stehen im Bericht.

### Tests

1. **Einheitentests je Stufe:** Filter erhält ein konstantes Feld, Gewichte summieren zu eins, Projektion in den Grenzfällen.
2. **Gradiententests:** jede Stufe und die ganze Kette gegen einen Differenzenquotienten; Adjungierten-Test ⟨Ay, z⟩ gleich ⟨y, Aᵀz⟩.
3. **FE-Tests:** Patchtest, Starrkörperbewegung ohne Energie, Symmetrie, Reaktionsgleichgewicht, Vergleich mit CalculiX auf demselben Modell.
4. **Regressionstest:** ein kleiner fester Fall mit festem Ergebnis (Hash des Dichtefelds).
5. **Systemtest:** Beispielbauteil von STEP bis Nachweisbericht.

### Reproduzierbarkeit

Deterministische Läufe, Konfigurations-Hash im Ergebnis, Protokoll als JSON-Zeilen, Versionsnummer im Konfigurationsformat mit Migration älterer Dateien.

### Externe Bausteine hinter Adaptern

CalculiX (Eingabedatei schreiben, Ergebnisdatei lesen), fTetWild (Tetraedernetz des Nachweises), STEP-Leser, Marching Cubes und Booleans. Jeder Adapter bekommt einen Test mit einer Beispieldatei. Ohne diese Bausteine läuft der Kern weiter.

### Projektstruktur

```text
voxwerk/
  pyproject.toml        Paketbeschreibung und Abhängigkeiten
  src/voxwerk/
    config/  core/  geometry_in/  material/  fem/
    design/  optimize/  manufacturing/  strength/  postprocess/
    validation/  report/  ui/
  tests/                Tests je Modul
  examples/             Beispielbauteile (STEP, Konfiguration)
  docs/                 dieses Konzept, Versionshinweise
```

## Eingaben und Zielvorgabe

Der Nutzer gibt nur das Folgende an. Jede weitere Größe ist eine Programmkonstante; sie steht im Bericht und lässt sich nur im Expertenfeld der Konfigurationsdatei ändern. Das Bauteil kommt als STEP oder STL aus dem CAD und ist der **Entwurfsraum**. Was im CAD ausgespart ist (Freiräume für Schraubenköpfe und Werkzeug, Sperrräume), bleibt leer und wird nicht gesondert markiert. Geometrie, Lasten und Lager stehen in der Konfigurationsdatei, bis zur GUI als YAML.

| Gruppe | Eingabe | Einheit |
| --- | --- | --- |
| Drucken | Schichthöhe | mm |
| Drucken | Maximaler Überhangwinkel | Grad von der Senkrechten (intern und in Dateien); Oberfläche, Prüfansicht und Meldungen zeigen ihn von der Waagerechten wie Bambu Studio, OrcaSlicer und PrusaSlicer: Anzeige = 90° − intern, 0° = aus (Nutzer, 05.12.2026) |
| Drucken | Maximale Brückenlänge | mm |
| Drucken | Kleinster Durchmesser in der XY-Ebene (senkrecht zur Druckrichtung), für die Schichthaftung | mm |
| Drucken | Druckrichtung: eine oder mehrere Bettflächen als Kandidaten | Auswahl im Modell |
| Material | Material aus einer Profilliste; Steifigkeit, Festigkeit, Dichte und Sicherheitsfaktor stehen im Profil | Auswahl |
| Rechnung | Voxelgröße (zugleich die Rechengenauigkeit: kleiner heißt genauer, aber langsamer) | mm |
| Ziel | Gewichtsreduktion | Prozent, Gramm oder Kilogramm |
| Markieren | Kräfte (Ort, Richtung, Betrag, Lastfall) und Lager | Auswahl im Modell |
| Markieren | Geschützte Bereiche, die nicht optimiert werden | Auswahl im Modell |

**Druckrichtung.** Der Nutzer legt sie fest. Gibt er mehr als eine Bettfläche als Kandidaten an, kann nach dem Eintragen von Kräften und Lagern eine Kurzsimulation die am besten passende wählen (Abschnitt „Zusatzfunktion“). Sie wählt nur unter den genannten Kandidaten; bei genau einer Bettfläche entfällt sie. Bahnen, Wände und Füllung sind in Version 1 keine Eingaben; sie kommen in Version 2 bis 3.

**Markieren.** Kräfte, Lager und geschützte Bereiche werden geometrisch ausgewählt: Zylinder (Bohrung: Mittelpunkt, Achse, Radius), Hohlzylinder (Wandung um eine Bohrung), Kegel (Senkung: Mittelpunkt, Achse, Radius an beiden Enden, Länge), Hohlkegel (Schale um eine Senkung), Flächenstück (eine gewölbte CAD-Fläche als Dreiecksnetz), Flächenschale (Schale darunter), Quader, Ebene oder eine Marker-Datei (STL der Fläche). In der GUI später durch Anklicken im 3D-Fenster; Bohrungen erkennt das Programm dann aus den Zylinderflächen der STEP-Datei und bietet sie zur Markierung an. Die Last wird als verteilte Knotenkräfte auf die markierte Fläche gebracht, nicht als Punktlast. Dieselbe Bohrung kann in mehreren Lastfällen verschieden belastet werden (mehrere Einträge mit verschiedenen Lastfall-Nummern); alle Fälle gelten als möglich, die Nachgiebigkeit wird gewichtet summiert, der Festigkeitsnachweis prüft jeden Fall einzeln.

**Rechengenauigkeit.** Die Voxelgröße ist die einzige Genauigkeitsangabe: kleiner heißt genauer, aber langsamer und speicherhungriger. Iterationsgrenze, Stufen der β-Fortsetzung und Löser-Toleranz sind interne Konstanten und stehen im Bericht. Die Festigkeitsprüfung am Voxelmodell löst mit `PRUEFTOLERANZ` = 1e-6 (seit 29.11.2026, Entscheidung des Nutzers; vorher 1e-8: am Fontblock 264 statt 218 s bei auf sechs Stellen gleicher Auslastung \[A\]), der Nachweis am Tetraedernetz weiter mit 1e-8. Startwerte \[A\], M2 stimmt sie ab: 150 Iterationen, β bis 8. Jeder Lauf endet an der festen Iterationsgrenze; einen automatischen Konvergenzabbruch gibt es seit dem 29.10.2026 nicht mehr (Entscheidung des Nutzers).

**Zielvorgabe.** Es gibt eine Zielvorgabe: maximale Steifigkeit bei der angegebenen Gewichtsreduktion, unter der Bedingung, dass in jedem Lastfall die Festigkeit mit dem Sicherheitsfaktor eingehalten wird. Die Reduktion bezieht sich auf die Masse des vollständig gefüllten Entwurfsraums ohne die geschützten Bereiche und wird als Prozent oder als absolute Masse (Gramm oder Kilogramm, die entfernt werden soll) eingegeben; aus der Dichte des Materials entsteht die Zielmasse. Sind Reduktion und Festigkeit zusammen nicht erreichbar, meldet das Programm das und schlägt die höchste erreichbare Reduktion vor.

**Verformungsgrenze (Nutzer, 23.12.2026; `optimize/verformung.py`).** Auf Wunsch, Voreinstellung aus: `verformung_mm` im Abschnitt `ziel`, eine Grenze für alle Lastfälle. Ziel bleibt die größte Steifigkeit bei der bestellten Reduktion; dazu kommt je Lastfall die Bedingung, dass sich kein Knoten der Flächen, an denen Kräfte oder Punktmassen angreifen, weiter als diese Grenze verschiebt. Freie Enden ohne Last zählen nicht. **Das Urteil fällt am fertigen Netz** (Abschnitt „Verformung und Lagerkräfte“), deshalb gehört die Grenze zum Nachweis; ohne ihn ist sie „nicht ausführbar“. Vor dem Lauf wird der voll gefüllte Entwurfsraum gerechnet: Überschreitet er die Grenze um mehr als 20 % (`VOXEL_SPIELRAUM`), bricht das Programm mit Meldung ab. Knapper daneben und bei Volumenlasten (dort kann weniger Material weniger Last heißen) steht nur ein Hinweis da, denn entschieden wird am Netz, und das Voxelmodell kann nachgiebiger sein. Hält das fertige Netz sie nicht, fragt das Fenster wie bei der Festigkeit, ob ab dem letzten Ergebnis weitergerechnet wird; von selbst startet nichts. Der weitere Lauf rechnet mit `verformung_im_lauf_mm` = Grenze geteilt durch das gemessene Verhältnis Netz zu Lauf, mal `VERFORMUNG_SICHERHEIT` = 0,98, aber nie strenger als das 1,1-fache (`VOLL_ABSTAND`) dessen, was das voll gefüllte Bauteil erreicht; das Urteil behält die Grenze des Nutzers. Hielt schon der Lauf seine Grenze nicht, empfiehlt das Programm weniger Reduktion nach derselben Formel wie bei der Festigkeit (r = erreichte Verformung durch die Grenze). Grenzen: kurze Belastung bei Raumtemperatur; unter Dauerlast oder Wärme verformt sich Kunststoff weiter.

**Grenzen je Kraft (Nutzer, 30.12.2026; `core/bewegung.py`).** Jede Kraft und jede Punktmasse kann zwei eigene Grenzen haben, Voreinstellung aus: höchstens verschieben (`verschiebung_mm`) und höchstens verdrehen (`verdrehung_grad`). *Verschieben:* Kein Knoten der Fläche bewegt sich weiter als die Grenze, gemessen in allen Richtungen (`verschiebung_richtung: alle`, Voreinstellung), in Kraftrichtung (`kraft`, nur in den Lastfällen, in denen diese Kraft wirkt) oder entlang einer CAD-Achse (`x`, `y`, `z`, vor und zurück). *Verdrehen:* der Winkel der starren Bewegung, die der Bewegung aller Flächen dieser Kraft am nächsten kommt; mehrere Bohrungen zählen also zusammen, als Drehung des Teils, das daran sitzt. Punkte auf einer Linie haben keine messbare Verdrehung, das ist ein Fehler. Alle Grenzen gelten in allen Lastfällen, soweit oben nichts anderes steht. Die gemeinsame Verformungsgrenze gilt nur noch für Kräfte ohne eigene Grenze für die Verschiebung. Vorprüfung, Urteil, Rückfrage und „So leicht wie möglich“ arbeiten mit der Grenze, die am weitesten ausgenutzt ist; der weitere Lauf rechnet mit einem gemeinsamen Faktor auf alle Grenzen (`grenzen_im_lauf`). Der Bericht nennt je Grenze Wert, Lastfall und ob sie eingehalten ist. An Lagern und an Flächen ohne Kraft gibt es keine Grenzen.

**Frequenzbereich freihalten (Nutzer, 31.12.2026; `core/frequenz.py`, `optimize/frequenz.py`).** Auf Wunsch, Voreinstellung aus: ein Bereich „von … bis … Hz“, in dem das Bauteil nicht mitschwingen soll (`frequenzbereiche: [{name, von_Hz, bis_Hz}]`, beliebig viele). Die Optimierung hebt dafür die niedrigste Frequenz über das obere Ende. Geprüft wird am fertigen Netz: Der Bereich ist frei, wenn keine Resonanzfrequenz darin liegt. Sonst wird das Teil beanstandet, und die Meldung nennt die störende Frequenz. Das Diagramm zeigt den Bereich farbig. Bei mehreren Bereichen zählt für die Optimierung das höchste Ende; geprüft wird jeder für sich. „Mindestens 120 Hz“ heißt 0 bis 120 Hz. Woher das Rütteln kommt, ist gleich: ein Motor am Bauteil oder die Maschine, an der es hängt. Ist die Frequenz mit der bestellten Reduktion nicht erreichbar, bleibt es bei der Reduktion, und das Programm nennt die erreichte Frequenz. Ohne Eintrag wird nichts davon gerechnet.

**So leicht wie möglich (Nutzer, 30.12.2026; `leichtsuche.py`, `optimize/leichtsuche.py`).** Auf Wunsch statt der festen Reduktion, Voreinstellung aus. Gesucht ist die größte Reduktion, bei der das fertige Bauteil alles einhält: Festigkeit mit Sicherheitsfaktor (Voxelmodell und fertiges Netz), die Verformungsgrenze am fertigen Netz, ein zusammenhängendes Teil, das alle Lager und Lasten erreicht, und das Knicken, wenn es verlangt ist. Mindestdicke und Brücken stehen im Bericht und steuern die Suche nicht. Die Verformungsgrenze und der Nachweis sind Pflicht, denn die Festigkeit allein begrenzt die Reduktion oft nicht. Die Optimierung selbst bleibt unverändert (größte Steifigkeit bei gegebener Reduktion); die Suche fährt ganze Läufe von außen. **Ablauf:** Die Schnellanalyse schätzt die erste Reduktion. Spricht die Prüfung des vollen Bauteils (nächster Absatz) dagegen, startet keine Runde. Hält die erste Runde nicht, rechnet die nächste Runde mit weniger Reduktion ab dem Stand der leichteren Runde weiter; hält sie, beginnt die nächste mit mehr Reduktion frisch. Ab einem zerfallenen Entwurf oder einem, der am fertigen Netz mehr als 1,5-mal so weich ist wie im Lauf (zu dünne Streben), wird nie weitergerechnet. Die strengere Grenze im Lauf aus dem vorigen Abschnitt gilt für die folgenden Runden. Geschätzt wird je Kennzahl (1 = Grenze) mit einem Potenzgesetz im Volumenanteil, gezielt wird auf 0,95. **Schluss:** Grenze auf 2 Prozentpunkte eingeschachtelt, vier Runden, Rand des Einstellbereichs, oder die Festigkeit hängt nicht am Material (zwei Runden fortgeschrieben auf 95 % Volumen bleiben über 1). Der Nutzer kann die Suche beenden. Geliefert wird das leichteste Ergebnis, das hielt; hielt keines, sagt das Programm es. Interne Konstanten [A]: vier Runden, Ziel 0,95, Schritt mindestens 5 Prozentpunkte und höchstens auf 60 % des Volumens, 25 % mehr Volumen nach einem Zerfall, 10 % Zuschlag in der letzten Runde ohne Ergebnis. Das Fenster zeigt neben der Verformungsgrenze, auch bei fester Reduktion, wie weit sich das voll gefüllte Bauteil verformt (grobes Gitter, nur zur Orientierung). Darunter steht bei der Suche der Sicherheitsfaktor, mit dem gerechnet wird; ein geänderter Wert im Feld gilt erst nach „Profil speichern“, das sagt die Zeile dann auch. **Rückfrage nach einem Lauf:** „Weiter mit neuen Werten“ rechnet nur bei gleicher oder geringerer Reduktion ab dem letzten Ergebnis; bei mehr Reduktion beginnt der Lauf frisch.

**Hält das volle Bauteil? (Nutzer, 30.12.2026; `projekt.pruefe_volles_teil`).** Vor jedem neuen Lauf wird das Bauteil ohne Gewichtsreduktion geprüft, zuerst am Voxelmodell. Ab 60 % Auslastung [A] rechnet das Programm es auch am fertigen Netz, denn das Voxelmodell ist zu günstig (Halter1: 81 % gegen 94 bis 103 %). Über 100 % sagt es, dass das Bauteil auch ohne Gewichtsreduktion nicht hält, ab 90 % [A], dass es schon an der Grenze ist (der Nachweis streut um 3 bis 10 %). Das Fenster zeigt dazu „Spannung Original“ und fragt, ob trotzdem gerechnet wird; auf der Kommandozeile steht es in Meldung und Bericht, und der Lauf geht weiter. Ohne den Nachweis am Netz gilt nur das Voxelmodell. Das Ergebnis liegt im Zwischenspeicher. Beim Fortsetzen, Weiterrechnen und neu Fertigstellen entfällt die Prüfung.

**Masse.** Angezeigt werden die Masse des gefüllten Entwurfsraums, die Zielmasse (nur Entwurfsraum) und getrennt davon die Masse der geschützten Zonen. Die Gesamtmasse des Bauteils ist Zielmasse plus geschützte Masse; die Zielvorgabe gilt nur für den optimierbaren Teil. Die Zielmasse bezieht sich auf das Voxelmodell; die Masse des fertigen Netzes weicht etwas ab (Teilfüllung am Rand, Glättung, wieder eingesetzte Bohrungen) und wird im Bericht mit der Abweichung ausgewiesen.

**Prüfungen vor dem Rechnen.** Der Mindestdurchmesser in der XY-Ebene und die Voxelgröße müssen zusammenpassen; als Faustregel gilt die dreifache Elementkante (ungeprüft \[A\], M2 misst es); sie bleibt die Rechenuntergrenze, empfohlen werden 4 Voxel (siehe "Haken Mindestdicke"). Mindestdurchmesser, Überhangwinkel und Brückenlänge können sich widersprechen; das Programm meldet welche, statt eine still zu verletzen. **Mehrere Lastfälle:** Die Nachgiebigkeit wird gewichtet summiert, der Festigkeitsnachweis gilt je Lastfall einzeln.

## Ablauf

Acht Schritte; Schritt 4 und 5 können sich wiederholen.

1. **Eingaben prüfen.** Widersprüche zwischen Mindestdurchmesser, Voxelgröße, Überhangwinkel und Brückenlänge, unlösbare Vorgaben: melden statt rechnen.
2. **Voxelisieren.** Das Modell wird ins Druckkoordinatensystem gedreht (Druckrichtung gleich z) und in ein Voxelgitter zerlegt. Der Entwurfsraum wird aktiv, geschützte Zonen werden fest vorgegeben (nicht optimiert), im CAD Ausgespartes bleibt leer. Die Voxelisierung verfälscht Bohrungsdurchmesser; Bohrungen werden am Ende aus dem CAD wieder eingesetzt.
3. **FE-Modell.** Hexaeder, orthotrope Konstitutivmatrix konstant je Element, Lager als gesperrte Freiheitsgrade, Lasten als verteilte Knotenkräfte, eine Lösung je Lastfall.
4. **SIMP-Schleife.** Nachgiebigkeit und Sensitivität, Dichtefilter (Mindestgröße), Heaviside-Projektion mit Fortsetzung, Überhangfilter entlang der Druckrichtung, Festigkeitsbedingung je Lastfall (P-Norm des Versagensindex, adjungierte Lösung), MMA unter Volumen- und Festigkeitsbedingungen. Der Lauf endet an der festen Iterationsgrenze, ohne Konvergenzabbruch (seit dem 29.10.2026). Je Iteration werden Nachgiebigkeit, Volumen und Grauanteil protokolliert. **Änderung 19.11.2026 (Nutzer bestätigt):** Die Festigkeitsbedingung läuft in der Schleife nicht mehr mit (`projekt.FESTIGKEIT_IN_SCHLEIFE = False`); Code und Gradiententests bleiben. Grund (gemessen, `docs/arbeitsstand.md`): Am Kragarm senkt sie die Auslastung am binarisierten Ergebnis um 0 bis 5 Prozent bei 50 bis 60 Prozent mehr Laufzeit, am Kopfhalter wirkt sie nicht; der Spannungsexponent q ändert daran kaum etwas. Die Festigkeit sichern Schnellanalyse vor dem Lauf, Nachweis am fertigen Ergebnis und die Nachrechnung mit geringerer Reduktion.
5. **Festigkeitsprüfung** am binarisierten Ergebnis: Versagensindex je Element und Lastfall, mit niedrigem, mittlerem und hohem Wert für Z-Festigkeit, Schubfestigkeit und G13 (aus der Streuung im Profil). Die Prüfung bestätigt die Bedingung aus der Schleife, weil die P-Norm das Maximum nur annähert. Liegt der bewertete Index (Abschnitt „Festigkeit“) trotzdem über der Grenze, schätzt das Programm mit einem Schritt der Formel unter „Vorgaben“ eine geringere Gewichtsreduktion und legt sie dem Nutzer vor (Nutzerentscheidung 18.12.2026; bis dahin rechnete es selbst bis zu dreimal nach): im Fenster als Rückfrage nach dem Lauf mit Schieber und Eingabefeld, voreingestellt auf die Empfehlung, und den Knöpfen „Abbrechen und Eingaben überarbeiten“ und „Weiter mit neuen Werten“; „Weiter“ rechnet ab dem Optimiererstand des Laufs (Warmstart). Auf der Kommandozeile steht die Empfehlung in Protokoll und Bericht, weitergerechnet wird mit `--weiter-ab`. Hält schon der volle Entwurfsraum nicht, gibt es keine Empfehlung, sondern den Hinweis, dass Last, Werkstoff, Lagerung oder Entwurfsraum sich ändern müssen. Der erste Lauf bleibt gespeichert, das Ziel wird nie still geändert. Spitzen an Voxel-Treppenstufen sind numerisch und werden geglättet bewertet \[A\]. Der Index in geschützten Zonen löst keine Nachbesserung aus und wird nur als Hinweis auf die Lasteinleitung berichtet.
6. **Geometrie.** Isofläche, Glättung, Netzprüfung (Mindestdurchmesser in XY, Brückenlänge), Bohrungen und Anschlussflächen aus dem CAD einsetzen, STL.
7. **Nachweis.** Tetraedernetz mit fTetWild und FE mit scikit-fem am geglätteten Endnetz; CalculiX als zusätzliche Gegenprobe.
8. **Bericht** mit Bereichen statt Einzelwerten: Masse, Steifigkeit, Auslastung, Warnungen.

**Drei Stützmodi für FDM.** Die Wahl gilt direkt für den Lauf in der gewählten
Drucklage. `ohne` verwendet den bisherigen Überhangfilter mit der eingestellten
Brückenbewertung in der Dichtekette. `minimieren` erlaubt, Material außerhalb
der Überhang- und Brückenvorgaben zu erhalten. Die Zielfunktion ergänzt die auf
den Startwert normierte Nachgiebigkeit um einen gewichteten Stützkennwert.
Dieser summiert schichtweise den quadrierten positiven Unterschied zwischen
Materialdichte und der von Überhangwinkel und zulässiger Brückenlänge
getragenen Dichte. Bezugsfläche ist die Projektion des CAD-Voxelraums auf
die Bettebene. Der Kennwert wird im nominalen Entwurf gebildet, auch bei b1n.
Voreinstellung für das Gewicht ist 1,0. Zum Vergleich lässt es sich unter
`experte.stuetzgewicht` als endliche Zahl ab 0 angeben. Das Gewicht und der
erreichte Wert stehen im Bericht. Der Kennwert ist eine
Näherung für Kontaktfläche. Das fertige Netz wird separat auf Stellen mit
Stützbedarf geprüft. `unbeschraenkt` verwendet keinen Überhang- oder
Brückenfilter. Festigkeitsprüfung, Mindestdickenanforderung und Zielmasse
bleiben in allen drei Modi erhalten. Stützstrukturen erzeugt der Slicer.

## Mathematische Festlegungen

**SIMP-Problem.** Nachgiebigkeit minimieren bei vorgegebenem Volumen und Festigkeitsbedingung je Lastfall (G\_k, Abschnitt „Festigkeit“), auf Wunsch dazu eine Verformungsbedingung je Lastfall (Abschnitt „Optimierer“), mit der Entwurfsvariablen x, der gefilterten Dichte ρ̃ und der physikalischen Dichte ρ̄ (bis M4 die projizierte Dichte, ab M5 die gedruckte Dichte ξ aus dem Überhang- und Brückenfilter; feste Elemente 1, leere 0):

```latex
\min_{x}\; c = F^{T}u \quad \text{s.t.} \quad K(\bar\rho)\,u = F,\quad \sum_e v_e\,\bar\rho_e \le V^{*},\quad G_k(\bar\rho, u_k) \le 1\ \forall k,\quad 0 \le x_e \le 1
```

```latex
C_e(\bar\rho_e) = C_{min} + \bar\rho_e^{\,p}\,(C_{ortho} - C_{min}),\quad C_{min} = E_{min}\,C_{ortho},\qquad p = 3\ [A]
```

**Leere Zonen im FE-System (Stand 18.11.2026, Testliste S4).** Die Formel mit `E_min` gilt für **aktive und feste** Elemente (graue Dichte bleibt nicht singulär). **Leere Zonen** (Dichte 0, keine Variable) liegen **nicht** im FE-System: Sie tragen weder zur Matrix noch zu den Grobmatrizen des Mehrgitters bei, ihre Skalierung wird ignoriert. Die Nummerierung bleibt die des vollen Gitters; Knoten ohne aktives oder festes Nachbarelement sind tot (Zeile und Spalte null, Lösung null, wie Lager). Ein zusammenhängender Teil aktiver Elemente ohne Lager und ohne Feder wird wie leer behandelt (seine Matrix wäre singulär; früher hielt ihn das `E_min` der leeren Elemente ringsum); eine Last an einem toten Knoten oder auf einem solchen Teil bricht mit einer Meldung ab. Gemessen am Kopfhalter (63 % leer): Nichtnullen −60 %, Lösung halbiert; das Ergebnis weicht um etwa 1e-7 in c ab und ist nicht bitgleich zu vorher.

**Matrixfreier Feinoperator (Testliste S5, optional mit Numba).** Auf der feinsten Stufe des Mehrgitters wird `K x` je Knoten aus den Elementmatrizen gerechnet, ohne die Matrix zu bauen; die Grobstufen bleiben Matrizen. Das Ergebnis ist gleich bis auf Rundung (1e-12 relativ, andere Summenreihenfolge), unabhängig von der Threadzahl. Programmkonstante `KNOTEN_BLOCK` = 2.048 Knoten je Arbeitspaket (`fem/matrixfrei.py`); der Rückfall auf AMG baut die Matrix bei Bedarf. Ohne Numba bleibt es bei CSR. Die Wahl steht im Parameter `feinoperator` (automatisch, numba, numpy).

**Schnellanalyse (Stand 19.11.2026, Entscheidung des Nutzers).** Ein Knopf (er ersetzt den vorgemerkten Knopf „kleinste Masse") schätzt in ein bis fünf Minuten, bis zu welcher Gewichtsreduktion das Teil unter der angegebenen Last noch hält. Kurzläufe auf grobem Gitter (30.000 Elemente, nie feiner als die Kante des Nutzers; 60 Iterationen mit verkürzter Fortführung, p alle 4, beta alle 9; Reduktionen 40, 70, 85 %) **ohne Festigkeitsbedingung** liefern das Verhältnis R der Auslastung des Ergebnisses zu der des vollen Entwurfsraums; die Auslastung F des vollen Raums kommt von einer Lösung am Gitter des Nutzers. Das Teil hält, solange R(V) · F · Sicherheitsfaktor ≤ 1. **Sicherheitsfaktor: Voreinstellung 2 (Nutzer), frei änderbar, nicht unter 1; er ersetzt den Sicherheitsfaktor des Werkstoffprofils (der in der Auslastung des Programms schon enthalten ist) und kommt nicht noch einmal dazu.** Die Anzeige ist eine Linie (Diagramm): zu jedem Faktor die größte mögliche Reduktion mit Spanne. Programmkonstanten (vorläufig [A], aus drei Teilen): Spanne −12 / +2 Prozentpunkte, `FLACH_SCHWELLE` 1,15, `ZIEL_ELEMENTE` 30.000, `REDUKTIONEN` 40 / 70 / 85, `SICHERHEIT_STANDARD` 2, `SICHERHEIT_ANZEIGE_MAX` 10. Sonderfall: Hängt R kaum von V ab (Kopfhalter), meldet die Analyse „eine schlanke Stelle bestimmt die Festigkeit". Es ist eine **Schätzung**, keine Prüfung; Festigkeitsprüfung und Netznachweis bleiben unberührt. Der Bericht hat einen Abschnitt dazu (Schätzung, Diagramm und Vergleich des vorhergesagten mit dem gemessenen Lastfaktor am Ergebnis); die Analyse liegt dafür als `<name>.schnellanalyse.json` neben der Konfiguration und zählt nur bei passendem Schlüssel. Entwurf und Messungen: `docs/schnellanalyse_entwurf.md`.

**Orthotrope Konstitutivmatrix.** Transversal isotrop um die Druckrichtung z. Eingaben E1 = E2, E3, ν12, ν13, G13; G12 = E1 / (2(1 + ν12)); ν31 = ν13·E3/E1 aus der Symmetrie der Nachgiebigkeitsmatrix S; C = S⁻¹. Die Nachgiebigkeitsmatrix muss positiv definit sein; für die Beispielwerte (E1 = 3500, E3 = 3300, ν = 0,36, G13 = 1250 MPa) ist sie es \[R\]. Die Konvention von ν13 (Kontraktion in 3 bei Zug in 1) wird einmal festgeschrieben.

**Modul in beliebiger Richtung** (Test für den Würfel und für geneigte Druckrichtungen), α = Winkel zur z-Achse:

```latex
\frac{1}{E(\alpha)} = \frac{\sin^4\alpha}{E_1} + \left(\frac{1}{G_{13}} - \frac{2\nu_{13}}{E_1}\right)\sin^2\alpha\cos^2\alpha + \frac{\cos^4\alpha}{E_3}
```

Die Formel stimmt mit einer Tensor-Rotation überein \[R\]. Im Beispiel liegt E(α) nur zwischen 3300 und 3500 MPa; ±30 % auf G13 ändern E(45°) um −22 % bzw. +18 % \[R\].

**Versagensindex je Element** (Spannungen im Druckkoordinatensystem, Maximalspannungs-Moden, X in der Schichtebene, Z quer dazu, S Zwischenschichtschub):

```latex
f = \max\left(\frac{\sigma_{zz}^{+}}{Z_t},\ \frac{\sigma_{zz}^{-}}{Z_c},\ \frac{\sqrt{\tau_{xz}^2+\tau_{yz}^2}}{S},\ \frac{\sigma_{\parallel}^{+}}{X_t},\ \frac{\sigma_{\parallel}^{-}}{X_c}\right) \le \frac{1}{SF}
```

σ∥⁺ ist der positive Teil der größten, σ∥⁻ der Betrag des negativen Teils der kleinsten Hauptspannung in der Schichtebene (aus σxx, σyy, τxy); σzz⁺ und σzz⁻ entsprechend für σzz. Das Kriterium ignoriert Wechselwirkungen. In der Literatur weichen klassische Kriterien (Maximalspannung, Tsai-Hill, Tsai-Wu, Hashin) bei mittleren Winkeln am stärksten von Versuchen ab \[L\]; Tsai-Wu oder Hoffman kommen dazu, wenn Messungen des Nutzers eine Wechselwirkung zeigen.

**Überhang.** Der Überhangfilter wirkt entlang der Druckrichtung auf die Dichte (nach Langelaar, Aufbau im Abschnitt „Numerische Methode“); Brücken kennt die Optimierung nicht (Abschnitt „Überhangfilter“); die Prüfung am Netz lässt Brücken bis zur maximalen Brückenlänge zu, wie der Slicer.

**Haken Brücke/Support (Nutzer, 03.11.2026; gebaut 08.11.2026).** Die Druckereingaben haben zwei Haken, `bruecke_aktiv` und `support_aktiv`. Tabelle: Support an = Überhangfilter (seit 30.11.2026 ohne Brückenterm, Abschnitt „Überhangfilter“); Brücke an = die Prüfung am Netz lässt Brücken bis zur Brückenlänge zu, Brücke aus (oder Länge 0) = sie lässt keine zu. Support aus = der Überhangfilter entfällt ganz (Drucker mit löslichem Support oder mehreren Düsen); das Brückenfeld hat dann **keine Wirkung**, und der Hinweis sagt es. Bei Support aus entfallen auch die Netzprüfung auf Brücken und Überhänge (Schritt „bruecken“: nicht angefordert) und die Warnung zu schwebenden geschützten Bereichen; die Druckausrichtung wählt weiter nach dem Stützbedarf \[A\]. **Migration:** Fehlen beide Haken in einer Datei oder einem Druckerprofil, gelten beide als an (wie vor den Haken), mit Hinweis; nur einer von beiden oder ein Wert, der nicht true/false ist, ist ein Fehler. Beim Schreiben stehen sie immer in der Datei.

**Haken Mindestdicke (Nutzer, 14.11.2026).** Dritter Haken `mindestdicke_aktiv` nach demselben Muster. Aus = keine Forderung an die Wandstärke: Das Feld `min_durchmesser_xy_mm` (oder Wandzahl und Wandbreite) darf fehlen oder 0 sein, die Messung "zu dünn" am Netz (Schritt "mindestdicke": nicht angefordert), die Hinweise zur Mindestdicke (`rechenhinweis`, `knappheitshinweis`) und die Beanstandung im Bericht entfallen. **Der Dichtefilter bleibt**, mit der Rechenuntergrenze d_rechnen = 3 x Voxelkante als Radius (er stabilisiert die Optimierung; gemessen kostet er rund 1 % der Iteration, der Brückenfilter dagegen etwa die Hälfte). Ein Weglassen des Filters ist nicht vorgesehen. **Migration:** Fehlt der Haken, gilt er als an, mit Hinweis. Hinweis bei knapper Auflösung: Liegt die Forderung unter 4 Voxeln (und bindet die Druckbarkeit), meldet das Programm es mit der empfohlenen Voxelkante; der Wert des Nutzers bleibt unverändert (gemessen: 0,45 % zu dünne Fläche bei 3 Voxeln, 0,01 % bei 4; je ein Lauf, \[A\]).

**Mindestgröße.** Eingabe ist der kleinste Durchmesser in der XY-Ebene (Schichthaftung): entweder direkt `min_durchmesser_xy_mm` oder abgeleitet aus dem Slicerprofil, `wandzahl` (ganze Zahl ab 2, Umrisslinien je Seite eines Stegs) und `wandbreite_mm`, mit d\_druck = 2 · Wandzahl · Wandbreite (2 und 0,45 mm ergeben 1,8 mm); genau eine der beiden Quellen, sonst Abbruch (Vorschlag `docs/archiv/vorschlag_wandbreite.md`). Daraus entsteht ein anisotroper Dichtefilter mit Radius R\_xy in der Schichtebene und R\_z in Druckrichtung; das Gewicht ist w = max(0, 1 − √((dx² + dy²)/R\_xy² + dz²/R\_z²)). R\_z ist eine interne Konstante (1,5-fache Voxelgröße \[A\]). Startwert: Bei Projektion mit η = 0,5 überlebt eine isolierte Wand der Breite b nur, wenn der gefilterte Wert in ihrer Mitte mindestens 0,5 beträgt. Für den Kegelfilter heißt das b ≥ (2 − √2) · R ≈ 0,59 · R; ein runder Stab braucht d ≥ R (eigene Herleitung für den kontinuierlichen Fall \[A\]). Damit auch Wände den Mindestdurchmesser einhalten, ist R\_xy = d\_min / 0,59 ≈ 1,7 · d\_min. An Verzweigungen können Engstellen entstehen. M2 prüft die Herleitung als Test mit dem implementierten Filter, misst am Ergebnis und darf R\_xy einmal anpassen. **Gemessen bei 1 mm Voxelkante (04.11.2026, Beispielbauteil, d\_min = 3 mm, b1n):** Mit R\_xy = 5,12 mm (Formel) liegen 0,0605 % der Fläche unter 3 mm (43 Stellen, keine Brücke); mit R\_xy = 3 mm sind es 0,6202 % (307 Stellen), also das 10-fache, bei kleinerem c (binär +3,03 % statt +6,05 % gegen v0) und rund 8 % kürzerer Iteration. Der kleinere Radius lässt mehr dünne Stellen zu und ist **keine** zulässige Abkürzung; die Formel bleibt. Ein Radius dazwischen ist gemessen (08.11.2026, Fortsetzung ab Iteration 50 wie oben, R\_xy = 4,0 mm): 0,400 % unter 3 mm (182 Stellen) bei c binär 9,139 gegen 9,365 (R\_xy = 5,12 mm: 0,129 %, 86 Stellen). Der Zusammenhang ist monoton, 4 mm erreicht die Güte der Formel nicht (dreifache dünne Fläche). Die Formel gilt als Druckbarkeitsregel; als Rechenuntergrenze gilt zusätzlich d\_rechnen = 3 · Voxelkante \[A\]; **der größere Wert von d\_druck und d\_rechnen gilt** für R\_xy. Bindet die Rechenuntergrenze, meldet das Programm einen Hinweis (kein Abbruch); Bericht und Konsole nennen beide Werte und welcher bindet (`docs/archiv/vorschlag_wandbreite.md`).

**Anfangs- und Endkanten bei „zu dünn“ (Nutzer, 01.12.2026).** Eine Unterseite unter dem Überhangwinkel beginnt mit einer Kante; ein waagerechter Schnitt knapp darüber ist schmaler als d\_min, gleich wie dick die Wand weiter oben wird (Fontblock: 70 % der gemeldeten Fläche). Eine dünne Stelle der Netzprüfung wird deshalb Schicht für Schicht nach unten und oben verfolgt; je Schicht darf sie um h\_s · tan θ\_w zur Seite wandern (θ\_w wirksamer axialer Überhangwinkel). In der Nachbarschicht liegt **Luft**, wenn das Material in dieser Reichweite unter der Meldeschranke bleibt, und ein **breiter Querschnitt**, wenn sein dünner Teil (Teilstücke ab der Meldeschranke) darunter bleibt; unter der ersten Schicht liegt das Bett. **Anfangskante:** unten Luft, oben breit; **Endkante:** unten breit, oben Luft; in beiden Fällen ist die dünne Säule höchstens ⌊d\_min / (h\_s · tan θ\_w)⌋ + 1 Schichten hoch. Kanten stehen im Bericht als Hinweis und zählen nicht als Mangel. Alles andere bleibt ein Mangel: Stellen auf dem Bett, Stellen mit Luft auf beiden Seiten, schräge dünne Rippen, die länger dünn bleiben. Ohne Überhangfilter (Support aus, Stützmodus minimieren, 90°) gibt es keine Kantenregel. Abnahme an drei Körpern (Prüfung vom 01.12.2026): dicker Keil → Hinweis, durchgehend dünne 45°-Rippe → Mangel, dünne Wand auf dem Bett → Mangel (`tests/test_duenne_kanten.py`).

## Numerische Methode

Hier steht, wie jede Rechnung aufgebaut ist. Werte in Klammern sind Startwerte, die M2 abstimmt.

### Annahmen

- Linear-elastisch, kleine Verformungen, statisch. Jeder Lastfall ist ein linearer Gleichungssatz K u = f. Eigengewicht ist eine normale Eingabe (Abschnitt `schwerkraft` mit `lastfall` (eine Nummer oder `alle`), `richtung` in CAD-Koordinaten und optional `beschleunigung_m_s2`, Vorgabe 9,80665 als Programmkonstante; 11.11.2026). Im Voxelmodell ist es eine **dichteabhängige Last** `f(ρ) = f_fest + V ρ` (Änderung 13.11.2026; vorher eine feste Last des vollen Raums, die auf Knoten ohne Material die Nachgiebigkeit beherrschte: gemessen 2,5e4 statt 9 N·mm am Beispiel `x achse lastarten`). `V` (dünnbesetzt, ndof × nel) trägt je Element die Last bei Dichte eins; `f_fest` sind die Lasten an Auswahlen. Die Ableitung der Nachgiebigkeit bekommt den Lastterm: `dc/dρ_e = −s'(ρ_e) u_eᵀ K_e,0 u_e + 2 (Vᵀ u)_e`; die adjungierte Ableitung der Festigkeitsbedingung `− (Vᵀ λ)_e` mit `K λ = −∂g/∂u` (Gradiententests gegen Differenzenquotienten, `tests/test_volumenlast_dichte.py`). Die Last hängt linear von der Dichte ab, die auch die Steifigkeit bestimmt (in b1n der jeweilige erodierte, mittlere oder dilatierte Entwurf); die Dichteinterpolation der Masse ist linear \[A\]. Volumenlasten zählen nicht zur Lasteinleitungszone (`Lastfall.angriffsknoten`). Lasten an gesperrten Freiheitsgraden fallen weg. Im Nachweis am Netz rechnet das tatsächliche Gewicht des fertigen Netzes (Volumenintegral ρ g v) \[A\]. **Fliehkraft** (Abschnitt `fliehkraft`, 11.11.2026): Der Körper dreht sich mit `drehzahl_U_min` (Umdrehungen je Minute) um eine Achse, gegeben durch `achse_punkt_mm` und `achse_richtung` (CAD-Koordinaten), `lastfall` wie bei der Schwerkraft. Die Volumenlast ist `f = ρ ω² r` mit `ω = 2π n / 60` in 1/s, der Dichte in t/mm³ und dem senkrechten Abstandsvektor `r` von der Achse in mm (t mm/s² = N, keine Umrechnung); sie zeigt von der Achse weg. Im Voxelmodell ist sie wie die Schwerkraft **dichteabhängig** (`V ρ`, siehe dort), konsistent auf die Knoten verteilt: `F_a = Σ_b M_ab f_b` mit der Massenmatrix des Würfelelements, für das lineare Feld exakt, Resultierende `ρ ω² V r(Schwerpunkt)` (Test). Lasten an gesperrten Freiheitsgraden fallen weg. Im Nachweis am Netz ist es das Volumenintegral über die Tetraeder des fertigen Teils. Eigengewicht und Fliehkraft im selben Lastfall addieren sich. Nicht gebaut: eine Achse mit Winkelbeschleunigung, mehrere Fliehkraft-Abschnitte (je Lastfall nur einer), Kreiselmomente \[A\].
- Material homogen transversal isotrop je Element; die Schichten sind abgebildet, Bahnen, Wände und Füllung nicht (Version 2 bis 3).
- **Druckkoordinatensystem:** Modell, Lasten und Lager werden einmal so gedreht, dass z die Druckrichtung ist. Materialmatrix, Filter und Ergebnisse liegen in diesem System, zurückgedreht wird erst beim Export. Damit sind alle Filter achsparallel. Grundsatz: Überhänge, Brücken, Schichten, Mindestdurchmesser und Schichtfestigkeit beziehen sich immer auf die gewählte Druckrichtung. „Senkrecht“ heißt parallel zur Druckrichtung, also rechtwinklig zum Druckbett (nach oben); „waagerecht“ heißt in der Schichtebene, also parallel zum Druckbett. Der Überhangwinkel wird von der Senkrechten gemessen: 0° ist eine senkrechte Wand, 90° eine waagerechte Fläche. Wird eine andere Druckrichtung gewählt, werden Gitter, Filter, Materialausrichtung und Prüfungen für diese Richtung neu aufgebaut; nichts davon wird aus einer anderen Richtung übernommen.

### Voxelisierung und Auswahlobjekte

- **Einlesen:** STEP oder STL. Die Längeneinheit wird aus der Datei gelesen und nach mm umgerechnet; ist sie unbekannt, bricht der Lauf ab.
- **Drehen:** Die Normale der gewählten Bettfläche wird auf +z gedreht, die Bettebene liegt bei z = 0. Das Gitter ist ein Quader um den Entwurfsraum mit Kantenlänge h und Gitterebenen bei Vielfachen von h ab der Bettebene.
- **Klassifizieren:** Ein Element gehört zum Entwurfsraum, wenn mindestens die Hälfte seines Volumens im Körper liegt (Startwert, gegen die exakten Werte von Quader und Zylinder geprüft \[A\]). Das Voxelvolumen weicht vom CAD-Volumen ab; die Abweichung steht im Bericht.
- **Auswahlobjekte** (Zylinder, Hohlzylinder, Kegel, Hohlkegel, Flächenstück, Flächenschale, Quader, Ebene, Marker-Datei) liefern Elementmengen (geschützte Bereiche) oder Knotenmengen (Lager, Kraftflächen). Flächenauswahlen (Zylinder, Kegel, Flächenstück, Ebene, Marker-Datei) nehmen die Knoten materieller Elemente (fest oder aktiv) im Abstand von höchstens einer Voxelkante zur Fläche; Volumenauswahlen (Hohlzylinder, Hohlkegel, Flächenschale, Quader) nehmen die Elemente, deren Mittelpunkt innen liegt \[A\]. Zylinder und Kegel haben eine Länge, damit keine anderen Bohrungen auf derselben Achse mitgenommen werden. **Senkung** (vom Nutzer am 26.11.2026 festgelegt): Die Schale ist innen die Kegelfläche, außen ein Loft zwischen den beiden Kreisen, je um den Offset vergrößert. Der Offset gilt also radial; der Kegel außen hat denselben Winkel, und am Übergang passt die Schale ohne Stufe auf den Ring der Bohrung. Senkrecht zur Fläche ist die Wand Offset mal cos(halber Öffnungswinkel), bei 90 Grad 0,71-mal so dick; das Markierfenster zeigt es an. Im Fenster wird die Senkung aus der CAD-Fläche erkannt (Normalen bilden mit der Achse denselben Winkel); eine Schutzzone um einen kegeligen Zapfen ist nicht vorgesehen. **Gewölbte Flächen** (Nutzer, 27.11.2026; nur bei STEP): Jede CAD-Fläche, die weder eben noch Zylinder noch Kegel ist (Kugel, Torus, Freiform, auch eine leicht gewölbte Fläche), wird im Fenster als **Flächenstück** angeboten: genau ihre Dreiecke, im CAD-System (`flaechenstueck: {eckpunkte_mm, dreiecke}`, Umlaufsinn mit Normale nach außen). Für Lager und Kraft fängt es die Knoten bis eine Voxelkante entlang der ganzen Fläche; Druck zählt nur Bauteildreiecke, deren Normale zur nächsten Stelle des Stücks passt (sonst käme bei Teilen dünner als eine Voxelkante die Rückseite dazu). Geschützt wird die **Flächenschale** (`flaechenschale`, dazu `dicke_mm`): was höchstens die Dicke unter der Fläche liegt, nur auf der Materialseite. Sie hat keinen exakten CAD-Körper und kommt aus den Voxeln zurück (Hinweis im Bericht); die anderen Zonen bleiben exakt. Bei STL gibt es kein Flächenstück, weil dort nicht bekannt ist, wo eine Fläche endet. Die **Art jeder CAD-Fläche** kommt aus OpenCASCADE; ist sie analytisch (Ebene, Zylinder, Kegel, Kugel, Torus), schließt sie die anderen Suchen aus (eine flache Kugelkappe passte geometrisch als Kegel mit 173 Grad). Eine CAD-Fläche gilt nur als eben, wenn sie auf 0,01 mm eben ist (`EBEN_WOELBUNG_MM`; gemessen an allen Beispielteilen: ebene Flächen 0 bis 4e-15 mm). **Eine Ebene ist ohne weitere Angabe unbegrenzt** und trifft jede Stelle des Bauteils auf ihr. Deshalb kann sie eine **Begrenzung** tragen, `begrenzung: {mittelpunkt_mm, achsen, kanten_mm}` (ein Quader um das Flächenstück; die dritte Achse steht auf der Ebene). Aus einem Klick im 3D-Fenster entsteht für Lager und Kraft auf einer ebenen Fläche immer eine begrenzte Ebene (das angeklickte ebene Stück plus 2 mm Rand); eine gekrümmte Fläche wird bei STEP zum Flächenstück, bei STL abgelehnt, statt auf eine unbegrenzte Ebene zurückzufallen. Beim Aufbau meldet das Programm, wenn eine unbegrenzte Ebene mehrere getrennte Flächenstücke trifft. Grund (M8-Test am Wandwinkel, 24.11.2026): Zwei unbegrenzte Ebenen sperrten 5.304 Knoten über das ganze Bauteil, die Kraft hing an unbeabsichtigten Lagern, und die Bohrungen blieben unversorgt.
- **Lager:** Standardmäßig sind alle drei Freiheitsgrade der Knoten der Auswahl gesperrt. Mit `richtungen: [x, z]` sperrt ein Lager nur die genannten Richtungen (CAD-Koordinaten; Gleitlager, Symmetrieränder). Die Richtungen werden mit dem Bauteil ins Druckkoordinatensystem übertragen; das geht nur bei achsparalleler Lage, bei schräger Lage und weniger als drei Richtungen bricht der Aufbau mit Meldung ab. Jede der drei Verschiebungsrichtungen muss von mindestens einem Lager gesperrt sein, sonst Abbruch (die Steifigkeitsmatrix wäre singulär); Drehungen werden nicht geprüft \[A\]. Der Nachweis am Netz sperrt dieselben Richtungen.
- **Federlager** (`federn`): Eine Auswahl ist elastisch gegen die Einspannung gehalten, statt gesperrt zu sein. Die Gesamtsteifigkeit je Richtung steht als `steifigkeit_N_mm: [kx, ky, kz]` (CAD-Koordinaten, N/mm; null heißt: in der Richtung keine Feder, mindestens eine Richtung über null). Sie verteilt sich gleichmäßig auf die Knoten der Auswahl (wie eine gleichmäßige Kraft) und kommt als Diagonalterm `D` auf die Steifigkeitsmatrix: `K_gesamt = K(s) + D`. `D` hängt nicht von der Dichte ab; die Ableitung der Nachgiebigkeit bleibt `-p rho^(p-1) (1 - E_min) u_e^T K_e,0 u_e`, der Federanteil ist konstant. Im Mehrgitter geht `D` als `P^T D P` in jede Grobstufe (einmal je Aufgabe gebaut). Ein Freiheitsgrad ist gesperrt oder gefedert: Wo ein Lager schon sperrt, fällt die Feder weg (Warnung). Eine Feder zählt bei der Abstützungsprüfung wie ein Lager, ein Bauteil darf allein an Federn hängen (`lager` darf dann fehlen). Zusammenhangsprüfung und Lasteinleitungszone behandeln Federknoten wie Lagerknoten. Am Tetraedernetz ist die Feder eine Flächenfeder, `k_d / A` je Fläche, als `Integral k u_d v_d dA` über die Randfacetten der Auswahl (positiv semidefinit; gleiche Knotenwerte wären auf quadratischen Tetraedern falsch, weil die Eckanteile negativ sind). Die Matrix trägt je Richtung genau den Gesamtwert (Test). Das Voxelmodell verteilt dagegen gleich auf die Knoten; beide sind Diskretisierungen derselben Feder \[A\] und weichen mit der Netzfeinheit etwas ab (nicht gemessen). Sehr weiche Federn gegen das Bauteil (Verhältnis Federsteifigkeit zu Bauteilsteifigkeit unter etwa 1e-4) machen das System fast singulär; der iterative Löser am Netz konvergiert dann nicht (gemessen am Quaderblock mit Feder 10 N/mm gegen 1e8 N/mm Blocksteifigkeit: kein Erfolg in 500 Schritten), der direkte schon.
- **Kraft am Lagerrand** (16.11.2026): Gehört ein Knoten der Kraftfläche auch zum Lager (zum Beispiel der Rand einer Bohrung, die das Lager ist), trägt er nichts: Seine Last läuft ohnehin ins Lager. Je Komponente übernehmen die übrigen Knoten den Rest, sodass die angegebene Gesamtkraft erhalten bleibt (Faktor Soll/Rest); eine Warnung nennt den Anteil der betroffenen Knoten. Liegt eine Komponente mit Last ganz an gesperrten Freiheitsgraden, ist das ein Fehler. Gesperrt wird je Freiheitsgrad, eine z-Kraft an einem nur in x gesperrten Knoten bleibt. Vorher brach der Aufbau in diesem Fall ab. Ein Moment der Kraft stimmt nach der Umverteilung nur näherungsweise.
- **Nicht gebrauchte Lager** (Nutzer, 31.12.2026; `postprocess/ungenutzte_lager.py`): Ein Lager, das bei den Kräften nichts trägt, muss nicht verbunden sein. Hängt an einem losen Körper des fertigen Netzes nur ein Lager oder eine Feder, kommt er samt geschütztem Ring heraus, die Prüfungen am Ergebnis rechnen ohne diese Auswahlen, und ein Hinweis nennt sie. Beanstandet bleibt ein loser Körper mit einer Kraft oder Punktmasse, einer ohne Lager und einer, der im Entwurf noch verbunden war (die Verbindung ist erst im Netz gerissen).
- **Bolzenlager** (Nutzer, 12.12.2026, Weg A, linear): Ein Lager, dessen Auswahlen alle Bohrungen (Zylinder) sind, kann statt x, y, z die Richtungen `radial`, `axial`, `tangential` sperren, bezogen auf die Achse der jeweiligen Bohrung (`richtungen: [radial, axial]`); beide Arten gemischt in einem Lager werden abgelehnt. Je Knoten der Wand ist radial der Abstand zur Achse senkrecht zu ihr, normiert, tangential das Kreuzprodukt aus Achse und radial; gesperrt wird der Projektor `Q_n = Σ e eᵀ` über die gewählten Richtungen. Ohne `tangential` dreht sich das Bauteil frei um den Bolzen, ohne `axial` gleitet es entlang. **Radial hält der Bolzen nur auf Druck** (Weg B, Nutzer 14.12.2026: „so wie es physikalisch am besten und realsten ist“; `fem/kontakt.py`): Signorini-Kontakt ohne Spiel und ohne Reibung gegen einen starren Bolzen, je Wandknoten n mit der radialen Richtung e_n nach außen: e·u ≥ 0 (kein Eindringen), p = e·(K u − f) ≥ 0 (der Bolzen drückt nur), p (e·u) = 0. Axial und tangential bleiben beidseitig, wie gewählt (Schulter, Verdrehsicherung). Gelöst mit der aktiven Menge: Die anliegenden Knoten sind radial gesperrt (die Projektion unten auf dieser Teilmenge), die übrigen frei; nach einer Lösung lösen sich Knoten, an denen der Bolzen zieht, und gelöste, die in den Bolzen wandern, liegen wieder an, bis sich nichts mehr ändert (Relativtoleranz `KONTAKT_TOLERANZ` = 1e-6, höchstens `KONTAKT_HOECHSTSCHRITTE` = 60 Lösungen, sonst Fehler). Ließe das Lösen das Bauteil frei beweglich, wird einzeln gelöst, solange die Lagerung hält; bleibt dabei Zug stehen, meldet das Programm ihn. Je Lastfall eine eigene Menge. **In der Optimierung** wird je Iteration einmal aus der Lösung der vorigen nachgeführt, die Ableitung gilt bei fester Menge; Nachrechnung, Festigkeitsprüfung, Spannungsbild, Lagewahl und der Nachweis am Netz rechnen bis zum Stillstand (am Netz beginnend bei der Menge des Voxelmodells). Gemessen (`docs/arbeitsstand.md`, „Bolzenlager, Weg B“): Am U-Halter zog bei Weg A die Wand an über der Hälfte der Knoten; der mit Weg A optimierte Entwurf war mit Kontakt um 25 % weicher. Gegen CalculiX (GAPUNI, eigenes nichtlineares Kontaktverfahren) am U-Halter bei 4 mm: Nachgiebigkeit +0,07 %, Verschiebungen 0,44 % (so groß wie der Effekt großer Verformungen in CalculiX), Kontaktmenge an 1155 von 1157 Knoten gleich. Da die Richtungen aus der Achse jeder Bohrung kommen, gilt das Bolzenlager in jeder Lage des Bauteils, nicht nur achsparallel. **Voxelmodell:** exakte Projektion statt Strafterm, `A = Π K Π + B Q` mit `Π = I − Q` an den Bolzenknoten und `B = Spur(K_nn) / 3` je Knoten, `K_nn` der volle Knotenblock (damit der Punkt-Jacobi wirksam bleibt); die Lösung erfüllt `Q u = 0` exakt. Im Mehrgitter ist die feinste Prolongation `Π P`, die Galerkin-Elemente an Bolzenknoten nehmen `Π_e K_e Π_e`, und die feinste Stufe schätzt den Spektralradius mit Lanczos statt mit der Elementschranke. Gemessen (`tests/test_schraeg.py`, Toleranz 1e-8): 17 bis 21 CG-Schritte gegen 17 bis 18 beim festen Lager, eine um 30 und 45 Grad gedrehte Gleitfläche 21 und 22 wie achsparallel. Ein Strafterm `α E h` brauchte 155 Schritte (α = 10), 429 (α = 100) und konvergierte bei α = 1000 nicht. **Regeln:** Ein Knoten, der auch in einem festen Lager liegt, gehört dem festen Lager (Warnung); eine Feder an einem Bolzenknoten ist ein Fehler. Kraftanteile in gesperrten Bolzenrichtungen trägt der Bolzen; sie werden aus den Knotenkräften genommen (Warnung mit Anteil), Volumenlasten an den Bolzenknoten werden projiziert. Mit Bolzenlager prüft der Aufbau alle sechs Starrkörperbewegungen, auch die Drehungen, und nennt eine freie Bewegung mit Achse oder Richtung in CAD-Koordinaten. Die Zusammenhangsprüfung der Festigkeit zählt an Bolzenknoten nur die gesperrten Richtungen; ein Teil an einer einzigen Bohrung ohne `tangential` gilt als labil. **Am Tetraedernetz:** dieselbe Facettenregel wie beim Lager; die Knoten der Facetten werden in die Eigenrichtungen ihres `Q` gedreht (`K' = Tᵀ K T`, `f' = Tᵀ f`, `u = T u'`), die ersten `Rang(Q)` gedrehten Freiheitsgrade gesperrt; der iterative Löser dreht seine Starrkörpermoden mit. Ein Punkt in Lager und Bolzenlager zugleich ist ein Fehler.
- **Symmetrie** (`symmetrie`): Der Entwurf wird spiegelsymmetrisch zu einer Ebene. Die Ebene steht in CAD-Koordinaten als `ebene: {punkt_mm, normale}` (wie bei einer Ebenenauswahl) und muss im Druckkoordinatensystem senkrecht auf einer Achse stehen (nur Achsvertauschung, keine schräge Lage). Je Achse ist eine Ebene möglich; zwei Ebenen in verschiedenen Achsen ergeben die vierfache Symmetrie. Umgesetzt wird sie als erste Stufe der Entwurfskette: `y = (x + P x) / 2` mit der Spiegelzuordnung `P` der aktiven Elemente. Das ist linear, erhält die Summe (und damit das Volumen), `P` ist eine Involution (die Stufe ist eine Projektion), rückwärts gilt `(g + P g) / 2`. Das Rechenmodell wird nicht halbiert; Last und Lager müssen nicht symmetrisch sein, die Symmetrie ist eine Vorgabe an die Form. Die Ebene wird auf die nächste Gitterebene gelegt (Vielfache der halben Voxelkante vom Gitterursprung), höchstens um eine Viertelkante; die Verschiebung steht in den Warnungen. Aktive Elemente ohne aktiven Spiegelpartner (Rand des Gitters, feste oder leere Zone gegenüber) bleiben frei; ihre Zahl steht in den Warnungen. Der Schutz der Lastelemente vor dem Überhangfilter gilt auch für deren Spiegelbilder, sonst wäre der gefilterte Entwurf nicht symmetrisch (gemessen: ohne das weicht ein einzelnes Lastelement ab). Eine Ebene senkrecht zur Druckrichtung wird bei aktivem Überhangfilter abgewiesen: Ein nach oben und unten spiegelbildlicher Entwurf hat auf einer Seite Überhänge. Eingabe im 3D-Fenster (Gruppe SYMMETRIE, drei Knöpfe, je zwei Klicks; die Ebene erscheint als durchsichtige Scheibe): **Mitte** (zwei parallele Flächen, die Ebene liegt in der Mitte dazwischen), **Senkrecht** (zwei Punkte, die Ebene steht in der Mitte der Verbindungslinie senkrecht zu ihr), **Durch Linie** (zwei Punkte, die Ebene enthält die Verbindungslinie; der Drehwinkel um die Linie wird gefragt, 0 Grad enthält zusätzlich die CAD-z-Richtung, 90 Grad steht quer dazu). Die Rechnung steht in `geometry_in/symmetrieebene.py`. Eine so gesetzte Ebene muss im Druckkoordinatensystem achsparallel liegen, sonst weist der Aufbau sie ab; eine schräg gesetzte Ebene wird erst beim Aufbau erkannt \[A\].
- **Drehsymmetrie** (`drehsymmetrie`; Nutzer, 31.12.2026): Auf Wunsch, Voreinstellung aus: Der Entwurf wiederholt sich n-mal um eine Achse (2 bis 100), wahlweise ist jeder Abschnitt in sich gespiegelt. Die Achse steht parallel zur Druckrichtung (ohne Druckverfahren: entlang x, y oder z). Last und Lager müssen nicht symmetrisch sein; die Drehsymmetrie ist eine Vorgabe an die Form. Stellen ohne passendes Gegenstück bleiben frei und werden gemeldet. Den Anfang der Teilung (0°) legt der Nutzer fest; bei gespiegelten Abschnitten liegt dort die Spiegellinie. Zusammen mit einer Symmetrieebene geht sie nicht. Umgesetzt ist sie als erste Stufe der Entwurfskette: `y = W D⁻¹ Wᵀ x`. `W` interpoliert linear von einem Polargitter eines Abschnitts (Weite etwa eine Voxelkante, je Schicht) auf die aktiven Elemente, `D` sind die Spaltensummen. Die Stufe ist linear und symmetrisch (rückwärts dieselbe Abbildung) und erhält Konstanten und Summe, also das Volumen. Das Voxelgitter ist nur gegen Drehungen um 90° abgeschlossen; die Abschnitte sind deshalb auf etwa eine Voxelkante gleich, nicht genauer. Der Lastschutz des Überhangfilters gilt in allen Abschnitten. Stützstreben entstehen erst danach und können verschieden sein.
- **Prüfung:** Jede Auswahl muss mindestens einen Knoten oder ein Element treffen, sonst Abbruch mit dem Namen der Auswahl.

### FE-Diskretisierung

- Regelmäßiges Gitter der Kantenlänge h, trilineares Hexaeder (H8) mit 2×2×2 Gauß-Punkten. Bei kubischen Elementen und fester Konstitutivmatrix ist K\_e proportional zu h (B ∝ 1/h, Volumen ∝ h³); die Einheitsmatrix wird einmal berechnet \[A\].
- K = Σ ρ\_e^p K\_e,0 plus der Anteil für E\_min. Nichtnullmuster und Indexlisten entstehen einmal, je Iteration wird nur der Wertevektor neu gebildet. Gesperrte Freiheitsgrade werden eliminiert.
- **Bekannter Nachteil:** Voll integrierte H8 überschätzen die Biegesteifigkeit dünner Rippen (Schublocking). Gegenmittel: Mindestgröße mit mindestens drei Elementen über die Dicke und Nachweis auf Tetraedern, der den Fehler zeigt \[A\].
- Leere Elemente bekommen E\_min als festes Verhältnis zu E\_0 (etwa 1e-9), damit K regulär bleibt. Das verschlechtert die Konditionierung und bestimmt die Löserwahl.

### Lager und Lasten

- Lager sind gesperrte Freiheitsgrade an der gesamten ausgewählten Fläche (zum Beispiel einer Bohrungswandung), nicht an einzelnen Knoten.
- Kräfte und Momente werden als statisch äquivalente Knotenkräfte auf die Knoten der Auswahl verteilt; das entspricht der Lastverteilung einer RBE3-Kopplung und braucht keinen zusätzlichen Freiheitsgrad \[A\]. Die Kraft wird gleichmäßig oder für Bolzenpressung kosinusförmig verteilt (liegt die belastete Hälfte nicht symmetrisch zum Schwerpunkt, etwa auf einem unregelmäßigen Netz, hebt ein kosinusgewichtetes Kräftepaar das Restmoment auf; die Summe bleibt), ein Moment als Kräftepaar f\_i = w\_i (ω × r\_i) mit I ω = M und dem Trägheitstensor I = Σ w\_i (|r\_i|² E − r\_i r\_i^T) der gewichteten Knotenmenge (r\_i Abstand vom Schwerpunkt; Knoten haben Gewicht eins, auf Randflächen des Nachweises ist es das Flächengewicht). Das ist **für jede Knotenmenge und jede Richtung exakt**; die frühere Formel f\_i = a · (m × r\_i) mit a = |M| / Σ|r\_i,⊥|² war nur bei Symmetrie oder ebener Knotenmenge exakt (bis 13 % daneben) und ergibt im symmetrischen Fall dasselbe (Änderung 11.11.2026) \[A\]. Prüfung: Die Summe der Knotenkräfte und ihr Moment stimmen mit der Eingabe überein. Die Kraft wirkt im Schwerpunkt der Knotenmenge; ein Hebelarm wird als Moment angegeben oder, bequemer, als **Fernkraft** über `angriffspunkt_mm` (CAD-Koordinaten): Das Programm addiert dann das Moment (Angriffspunkt − Schwerpunkt) × Kraft zum Moment (11.11.2026; nur mit `kraft_N`, nicht mit einem Druck). **Torsion** (`torsion_Nmm`, nur auf einer Zylinderauswahl) ist ein Moment um die Achse des Zylinders (Rechte-Hand-Regel um die Achsrichtung der Auswahl) und kommt wie ein Moment dazu; Voxelmodell und Netz bilden das Moment mit derselben Funktion (`wirkendes_moment`). Eine starre Kopplung würde das Loch künstlich versteifen und wird nicht verwendet.
- **Eine Last auf mehrere Flächen oder Bohrungen (Nutzer, 12.11.2026).** `auswahl` einer Kraft darf eine Liste von Auswahlen sein (Flächen, Bohrungen, gemischt); die Last gilt für ihre **Vereinigung**. Verteilt wird **statisch nach Fläche** (Entscheidung des Nutzers): Auf dem Voxelgitter trägt jeder Knoten der Vereinigung gleich viel (ein Knoten in zwei Auswahlen zählt einmal; auf dem Gitter ist das näherungsweise proportional zur Fläche), am Netz ist es eine gleichmäßige Flächenlast über die Vereinigung der Randfacetten (eine Facette in zwei Auswahlen zählt einmal). Kraft, Moment, Fernkraft und Druck beziehen sich auf die Gesamtheit; das Moment wirkt um den Schwerpunkt der Vereinigung, der Druck ist `-p Σ A_i n_i` über die Vereinigung der Dreiecke. Die Verteilung hängt nicht von der Steifigkeit des Bauteils ab. Bolzenpressung und Torsion gelten nur für eine einzelne Bohrung (Achse, Wandung) und werden bei mehreren Auswahlen mit Meldung abgelehnt. Nicht gebaut: **starre Kopplung** der Stellen (Verteilung nach Steifigkeit, wie eine starre Platte auf Schrauben; Zwangsbedingung im Löser, derselbe Baustein wie die starre Kopplung der Baugruppe in v2, `docs/v2.md`) \[A\]. **Dasselbe gilt für Lager und Federlager (Nutzer, 13.11.2026):** `auswahl` darf auch dort eine Liste sein. Ein Lager sperrt die Vereinigung aller Auswahlen in seinen Richtungen (so viel wie dieselben Auswahlen als einzelne Lager), die Gesamtsteifigkeit eines Federlagers verteilt sich auf die Vereinigung (am Netz als Flächenfeder über die Vereinigung der Randfacetten). Druck und Moment sind Arten der Kraft-Eintragung und gelten damit schon für mehrere Auswahlen. Nur die Torsion bleibt bei einer einzelnen Bohrung, weil sie an deren Achse hängt; für mehrere Wellen je einen Eintrag. Eingabe im 3D-Fenster: Knopf „Mehrfach“ (Stellen nacheinander anklicken, Knopf erneut drücken, ein Dialog fragt, ob daraus eine Kraft, ein Druck, ein Moment, ein Lager oder ein Federlager wird).
- **Flächendruck statt Kraft (Nutzer, 11.11.2026).** Eine Last darf statt `kraft_N` einen Druck `druck_MPa` nennen (positiv drückt ins Bauteil, beides zugleich ist ein Fehler). Die Resultierende ist F = −p Σ A\_i n\_i über die Dreiecke des Bauteils in der Auswahl (Vektorfläche, auch für gewölbte Flächen exakt) und wird wie eine Kraft auf die Knoten verteilt. Hebt sich die Vektorfläche zu mehr als der Hälfte auf (etwa ganze Bohrung, zwei Gegenseiten), bricht die Eingabe mit einer Meldung ab; für Bohrungen gilt weiter die Bolzenpressung mit einer Kraft.
- Prüfung nach jeder Lösung: Summe der Reaktionskräfte gleich Summe der Lasten.
- **Lasten in beide Richtungen (Nutzer, 21.12.2026).** Eine Last (Kraft, Druck, Moment, Torsion) darf mit `gegenanteil: g` (g > 0; 1 heißt gleich groß) auch umgekehrt wirken. Zu ihrem Lastfall k entsteht dann ein **Gegenlastfall**: Alle Lasten von k gelten darin weiter; die mit `gegenanteil` haben den Faktor −g, die übrigen sowie Schwerkraft und Fliehkraft bleiben unverändert. Mehrere solche Lasten in k kehren sich gemeinsam um. Der Gegenlastfall ist ein gewöhnlicher Lastfall (Gewicht 1, eigene Festigkeitsprüfung, eigene Kontaktmenge) mit einer Nummer hinter den angelegten; in Meldungen heißt er „k (Gegenrichtung)“. Aufbau und Netz bilden seine Lasten neu, nicht durch Vorzeichenwechsel des Lastvektors: Eine Bolzenpressung drückt in Gegenrichtung auf die andere Hälfte der Bohrung. Nötig ist er, weil die Festigkeit für Zug und Druck verschieden ist. **Ohne zweite Lösung:** Ist der Lastvektor eines Lastfalls ein Vielfaches eines anderen (f_j = a f_i, Abweichung höchstens 1e-13 des größten Eintrags) und gibt es keinen radialen Bolzenkontakt, gilt u_j = a u_i. Geprüft wird die **statische** Festigkeit in beiden Richtungen, keine Ermüdung.
- **Gemeinsamer Bereich um mehrere Flächen (Nutzer, 30.12.2026; Auswahlart `vertiefung`, `geometry_in/vertiefung.py`).** Zusammenhängende Flächen einer Vertiefung (Sechskant oder runde Senkung samt 45°-Fase, Boden und Bohrung), mit Strg gewählt, ergeben **einen** geschützten Bereich. In jeder Höhe längs der Achse ist er der Umriss der Seitenflächen, rundherum um den Offset größer (senkrecht zur Achse gemessen, wie beim Hohlkegel); seine Höhe ist die der Flächen. Ein gewählter Boden wird um denselben Offset ins Material dicker. Der Bereich ist die Vereinigung konvexer Abschnitte und schließt den Hohlraum ein, in dem kein Material liegt. Voraussetzung: Die Wände liegen rundherum (größte Lücke 150° \[A\]), der Umriss ist überall nach außen gewölbt, und sie zeigen nach innen; sonst bleibt es bei einem Bereich je Fläche. Außenseiten zählen nie als gemeinsamer Bereich, sonst wäre das ganze Innere geschützt. Im STL und STEP ist er exakt (runde Abschnitte als Zylinder und Kegel). **Verlängern:** Bereiche um Bohrungen, Zapfen, Senkungen und gemeinsame Bereiche dürfen an beiden Enden länger sein als ihre Flächen; hinter einem Sackloch ist dann auch der Kern geschützt.
- **Verstellbare Kraft (Nutzer, 30.12.2026; `core/drehbereich.py`).** Eine Kraft darf ihre Richtung in einem Winkelbereich ändern, etwa am Gelenk einer verstellbaren Lampe: `drehbereich: {von_grad, bis_grad, achse}` mit `achse` = `auswahl` (Achse der Bohrung oder Senkrechte der Fläche), `x`, `y` oder `z`. Die eingegebene Richtung ist 0°, positiv ist die Drehung nach der Rechte-Hand-Regel. Betrag und Angriffsfläche bleiben gleich. Der Bereich wird durch gleichmäßig verteilte **Stellungen** im Abstand von höchstens 30° ersetzt, beide Enden sind dabei (bei 360° zählt das doppelte Ende einmal). Jede Stellung ist ein gewöhnlicher Lastfall (Gewicht 1, eigene Festigkeitsprüfung); die erste behält die Nummer des angelegten Lastfalls, die übrigen stehen hinter den angelegten und den Gegenlastfällen. In Meldungen heißt sie „k (30°)“. Begründung der 30°: Zwischen zwei Stellungen ist eine lineare Größe höchstens 1/cos 15° = 3,5 % größer als der größte Betrag an den beiden Nachbarn. Kräfte mit Drehbereich im selben Lastfall drehen gemeinsam und brauchen deshalb dieselben Winkel; alle anderen Lasten und die Schwerkraft gelten in jeder Stellung unverändert. Drehbereich und `gegenanteil` im selben Lastfall schließen sich aus. **Höchstens drei Lösungen:** Der Lastvektor ist F(w) = F\_fest + cos w · F\_a + sin w · F\_b, die Lösungen weiterer Stellungen werden zusammengesetzt (`fem/lasten.py`, `lastsummen`), sofern der Lastvektor linear von der Kraft abhängt; das wird an den Vektoren geprüft (Rest höchstens 1e-11), nicht vorausgesetzt.
- **Punktmassen und Beschleunigung (Nutzer, 21.12.2026).** Eine Beschleunigung (`beschleunigungen`: `lastfall`, `richtung`, `wert_g` mit 1 g = 9,80665 m/s², optional `gegenanteil`) belastet in ihrem Lastfall das Bauteil und jede Punktmasse. `richtung` ist wie bei der Schwerkraft die Richtung der **Kraft auf die Massen**, nicht die der Bewegung. Eine Punktmasse (`punktmassen`: `masse_g`, `schwerpunkt_mm`, `auswahl`) ist starr gedacht \[A\] und wirkt als Fernkraft F = m a\_k im Schwerpunkt der Masse, verteilt wie jede Kraft auf die Vereinigung ihrer Auswahlen; sie versteift das Bauteil nicht (Ausnahme nur bei den Resonanzfrequenzen: `verbindet_starr`, siehe dort). a\_k ist die Vektorsumme aller Beschleunigungen und der Schwerkraft im Lastfall k. Mit Fliehkraft kommt m ω² r dazu, r senkrecht von der Drehachse zum Schwerpunkt der Masse. Die Last des Bauteils selbst bleibt dichteabhängig (`V ρ`), die der Punktmasse hängt nicht von der Dichte ab. Punktmassen zählen nicht zum Volumen, zur Zielmasse und zum Bauteilgewicht; ihre Auswahl ist eine Lasteinleitung wie bei einer Kraft. **Gegenrichtung:** Beschleunigungen mit `gegenanteil: g` haben im Gegenlastfall den Faktor −g, für Bauteil und Punktmassen; die Schwerkraft bleibt unverändert. **Lastfälle:** Ein Lastfall braucht mindestens eine Kraft oder eine Punktmasse, auf die eine Beschleunigung, die Schwerkraft oder die Fliehkraft wirkt; das Bauteilgewicht allein genügt nicht (es verschwände mit dem Material). `schwerkraft` gilt für einen Lastfall oder mit `lastfall: alle` für jeden. Die Rechnung bleibt **statisch**: Die Beschleunigung ist ein Höchstwert, der langsam aufgebracht wird; ein Aufschaukeln durch Schwingung ist nicht enthalten. Nicht gebaut: ein frei fliegendes Bauteil ohne Lager, die Drehträgheit der Punktmasse, Winkelbeschleunigung.
- Mehrere Lastfälle: gewichtete Summe der Nachgiebigkeiten Σ w\_k c\_k, jeder Lastfall eine eigene Lösung. Alle Gewichte w\_k sind 1; sie sind in Version 1 nicht einstellbar.

### Dichtekette und Sensitivitäten

Die Entwurfsvariable x\_e liegt in \[0, 1\] und existiert nur für aktive Elemente. Die Kette läuft: Dichtefilter, Heaviside-Projektion, Überhangfilter (ab M5; er kennt feste Elemente bereits als stützend und leere als Lücke), Setzen der festen Elemente (geschützte Zonen, Dichte 1) und der leeren Elemente (Dichte 0), die keine Entwurfsvariablen sind, SIMP-Interpolation.

```latex
\tilde\rho = W x,\qquad \bar\rho = \frac{\tanh(\beta\eta)+\tanh(\beta(\tilde\rho-\eta))}{\tanh(\beta\eta)+\tanh(\beta(1-\eta))},\qquad \frac{\partial c}{\partial \rho_e} = -p\,\rho_e^{\,p-1}\,u_e^{T}\left(K_{e,0}-K_{e,min}\right)u_e
```

```latex
\frac{\partial c}{\partial x} = W^{T}\left(\frac{\partial \bar\rho}{\partial \tilde\rho}\odot O^{T}\,\frac{\partial c}{\partial \rho}\right)
```

W ist die zeilennormierte, anisotrope Kegelgewichtung (Radien R\_xy und R\_z) (Normierung am Rand des Entwurfsraums; feste und leere Elemente sind nicht Teil des Filters). O^T ist die adjungierte Wirkung des Überhangfilters. Die Nachgiebigkeit ist selbstadjungiert, es braucht keine zusätzliche Adjungierten-Lösung; die Festigkeitsbedingung braucht je Lastfall eine adjungierte Lösung mit derselben Faktorisierung. Jede Stufe liefert `forward` und `backward`, ihre Konsistenz wird einzeln getestet. Das Volumen wird auf der letzten Dichte der Kette vor dem Setzen der festen und leeren Elemente gebildet (ohne Überhangfilter ρ̄, mit Überhangfilter dessen Ausgabe): V = Σ v\_e ρ\_e; Volumen und Zielmasse zählen nur aktive Elemente; die geschützte Masse wird erst im Bericht addiert. Feste Elemente tragen zur Steifigkeitsmatrix bei, haben aber keine Sensitivität.

### Optimierer

- Engine: MMA (pyMOTO) mit Volumenbedingung und je Lastfall einer Festigkeitsbedingung. OC nur in M2 als Vergleich für den Fall ohne Festigkeitsbedingung. Zielfunktion auf den Startwert normiert (c/c₀); Bedingungen als V/V\* − 1 ≤ 0 und G\_k − 1 ≤ 0; Bewegungsgrenze 0,2 \[A\].
- **Verformungsbedingung (Nutzer, 23.12.2026), nur mit Verformungsgrenze:** je Lastfall U\_k = c\_k · (Mittel\_i (|u\_i| / u\_max)^P)^(1/P) ≤ 1 mit P = 12 über alle Knoten, an denen Kräfte oder Punktmassen angreifen; c\_k ist dieselbe gedämpfte Normierung wie bei G\_k (α = 0,5) und gilt in der Ableitung als Konstante. Sensitivität mit einer adjungierten Lösung je Lastfall: K λ = −∂U\_k/∂u, dU\_k/dρ\_e = s'(ρ\_e) λ\_eᵀ K\_e,0 u\_e − (Vᵀ λ)\_e. Ist eine Last das Vielfache einer früheren (Gegenrichtung), entfällt ihre Lösung. Bei b1n gilt sie am erodierten Entwurf; lose Lastknoten, die ihre Last abgegeben haben, zählen nicht. Die Bedingung geht mit dem Faktor `VERFORMUNG_GEWICHT` = 0,05 in MMA: Erfüllbar ändert er nichts, unerreichbar geht die bestellte Reduktion vor (ohne ihn nahm der Kragarm bis zu 41 % mehr Masse). Im Lauf gilt sie als eingehalten bis 2 % über der Grenze (`VERFORMUNG_TOLERANZ`). **Mit Grenzen je Kraft (`optimize/grenzverbund.py`)** bleibt es bei einer Bedingung und einer adjungierten Lösung je Lastfall: Je Grenze g wird ein Anteil q\_g gebildet, bei einer Verschiebung das P-Mittel über ihre Knoten wie oben (|u\_i| oder |u\_i · d|), bei einer Verdrehung |ω| / ω\_max mit ω = Σ\_i A\_i u\_i (kleinste Quadrate, linear in u). Die Bedingung ist c\_k · (Σ\_g q\_g^P)^(1/P) ≤ 1 mit demselben P und derselben Normierung auf den größten wahren Anteil.
- **Frequenzbedingung (Nutzer, 31.12.2026), nur mit Frequenzbereich:** Mit K φ\_i = λ\_i M φ\_i, φ\_iᵀ M φ\_i = 1 und λ\* = (2π f\*)², f\* das höchste Bereichsende, gilt (Σ\_i (λ\* / λ\_i)^P)^(1/P) ≤ 1 mit P = 8 über die vier tiefsten Schwingungen. Die P-Norm liegt nie unter dem größten Wert, die Bedingung ist also auf der sicheren Seite, und sie bleibt ableitbar, wenn zwei Frequenzen zusammenfallen. Sensitivität ohne adjungierte Lösung: dλ\_i/dρ\_e = s'(ρ\_e) φ\_eᵀ K\_e,0 φ\_e − λ\_i φ\_eᵀ (dM\_e/dρ\_e) φ\_e. Masse je Element ρ\_e · Dichte · Volumen, zu gleichen Teilen auf seine acht Knoten; unter ρ = 0,1 fällt sie mit ρ⁶, sonst schwängen fast leere Elemente für sich. Punktmassen wie im Nachweis, sie wiegen nur (auch mit `verbindet_starr`). Gelöst mit Unterraumiteration und dem Löser der Iteration, ein Durchgang je Iteration mit den Formen der vorigen. Bei b1n gilt sie am erodierten Entwurf; die Frequenz am Netz liegt dann höher. Die Bedingung geht wie die Verformung mit dem Faktor 0,05 in MMA (`FREQUENZ_GEWICHT`): Unerreichbar geht die bestellte Reduktion vor.
- Fortsetzung: p von 1 auf 3, β von 1 aufwärts in Stufen (Startwerte). Der Lauf endet an der festen Iterationsgrenze; Änderung von x und Grauanteil sind Diagnosegrößen und keine Abbruchbedingung (seit dem 29.10.2026). Je Iteration werden Nachgiebigkeit, Volumen, Festigkeitswert G\_k je Lastfall, Grauanteil und maximale Änderung protokolliert.
- Startwert ist der Volumenanteil, kein Zufall; der Lauf ist deterministisch.

### Überhangfilter

Die Formulierung von Langelaar (2016, 2017) läuft Schicht für Schicht entlang der Druckrichtung: Für jedes Element wird die maximal druckbare Dichte als glattes Maximum der stützenden Elemente der Schicht darunter gebildet, die gedruckte Dichte ist das glatte Minimum aus gewünschter und maximal druckbarer Dichte. Die Referenzimplementierung (pyMOTO) arbeitet auf strukturierten Gittern mit Richtungen entlang der Koordinatenachsen, was durch das Druckkoordinatensystem immer gilt \[L\]. Parameter der Referenz (pyMOTO OverhangFilter): overhang\_angle in Grad, gemessen von der Druckrichtung (Standard 45), p = 40, ξ₀ = 0,5, ε = 1e-4, nsampling = 8; die Standard-Druckrichtung dort ist y, bei uns direction = (0, 0, 1) \[L\]. Im Original von Langelaar hängt der Winkel am Gitter (45° bei Würfeln) und ist nur über das Seitenverhältnis der Elemente einstellbar \[L\]; ob pyMOTO andere Winkel auf Würfelgittern richtig umsetzt, prüft M5 am Testkörper. Das Druckbett gilt als vollständig stützend. Feste Elemente (geschützte Zonen) gehen als gedruckt und stützend ein (ξ = 1), leere als nicht stützend (ξ = 0); gefiltert werden nur aktive Elemente. **Ausgenommen sind die aktiven Elemente, die an einem Lastknoten irgendeines Lastfalls hängen** (Lastknoten: Knoten mit einer Kraftkomponente ≠ 0): Für sie gilt am Stufenausgang ξ gleich der Eingangsdichte der Stufe statt des Überhangabzugs, die Ableitung nach der Eingangsdichte ist dort 1; die Elemente darüber werden wie bisher gefiltert und sehen die gefilterte Dichte der geschützten als Stütze. Grund: Bei 1,5 und 1,75 mm setzte der Filter die unterste Zeile über dem Hohlraum neben den Lastknoten auf den Filterrest 0,004975 und trennte die Last vom tragenden Material (c des Volldesigns 2.732 bzw. 3.550 statt rund 5,3; mit der Ausnahme 5,20 bzw. 5,37, Messung vom 07.11.2026, Entscheidung des Nutzers vom 06.11.2026). Gemessen nur am Volldesign eines Bauteils \[A\]; ob der Schutz auf die Elemente an den Lastknoten beschränkt bleibt oder eine Lage mehr umfasst, ist nicht entschieden. Material auf einer geschützten Zone gilt damit als gestützt; Überhänge der geschützten Zonen selbst meldet die Prüfung am Netz. **Stütze unter geschützten Zonen (Nutzer, 27.11.2026):** Im Modus `ohne` bekommt MMA eine eigene Nebenbedingung: Je Unterseitenelement einer Zone (festes Element oberhalb der Bettschicht, das die Zone allein mit weniger als 0,5 stützt, `ZONENSTUETZE_UNTERSEITE`) zählt `max(min(S_voll, 1) − S, 0)²`, mit S dem glatten Maximum des Filters über die gedruckte Dichte der Lage darunter und S_voll demselben bei vollem Entwurfsraum; gemittelt über die Unterseitenelemente, höchstens `ZONENSTUETZE_TOLERANZ` = 1e-3 [A]. Eine volle Stütze genügt (das glatte Maximum gibt 1,0, sobald eine Stütze voll da ist). Was bei vollem Entwurfsraum nicht stützbar ist (`unerreichbare_elemente`), zählt nicht. Die Zonen bleiben fest (Dichte 1 im FE-Modell). Anlass: Fontblock, im Ergebnis schwebten 2.702 von 2.730 Elementen einer Kraftzone, nötig wären 55 gewesen. Im Modus `minimieren` zählten die Zonen schon im Stützkennwert mit. Die Sensitivität läuft rückwärts durch die Schichten. Die Originalarbeit ist nicht im Volltext gelesen. Löcher quer zur Druckrichtung haben oben einen Überhang, den der Filter an den geschützten Bohrungswandungen nicht entfernt; das ist ein offener Punkt.

**Winkel auf dem Würfelgitter: Stütze über mehrere Schichten (Nutzerentscheidung 30.11.2026, ersetzt die Rundung auf die Nachbarabstände).** Bis dahin ergab sich der Stützbereich nur aus den Nachbarabständen in der Schicht darunter (0, h, √2·h, 2·h …); darstellbar waren 0°, 45°, 54,7°, 63,4° …, und jeder Winkel unter 45° wirkte wie 0°. Jetzt: Die Steigung t = tan θ wird durch den größten Bruch p/q ≤ t mit q ≤ `Q_MAX` = 6 \[A\] ersetzt (sichere Seite; bei genau 45° 1/1, Rundung von tan 45° abgefangen). Für j = 1 … q ist der erlaubte Versatz über j Schichten der ganzzahlige Radius r\_j = ⌈j·p/q⌉, in der Ebene die Kreisscheibe S\_j = {s ∈ ℤ² : |s|² ≤ r\_j²}. Je Fenster Ξ\_i^(j) = smax über S\_j der gedruckten Dichte der Schicht i−j (Q aus |S\_j| wie Gleichung (6)); die Tragfähigkeit C\_i ist das glatte Minimum der Fenster in der Reihenfolge j = 1 … q (das glatte Minimum ist nicht assoziativ, die Reihenfolge ist deshalb festgelegt), die gedruckte Dichte ξ\_i = smin(ρ\_i, C\_i). Fenster, die unter die Bettschicht reichen, entfallen (das Bett trägt). Bei q = 1 ist das der Filter nach Langelaar unverändert (45°: bitgleich zum Stand davor; ebenso 0° und atan 2). **Wirksamer Winkel** atan(p/q) in Achsrichtung; diagonal ist die Regel strenger (30° Eingabe: axial 26,57°, diagonal 19,47°; 45°: 45° und 35,26° wie bisher). Prüfansicht und Bericht nennen beide. Herleitung, Gegenbeispiele und Messungen: `docs/vorschlag_ueberhangwinkel.md` (mit der Prüfung durch Codex). Nicht richtungsgleich und örtliche 45°-Stufen sind Eigenschaften der Regel; ob die Stufen nach Glättung und Slicer drucken, prüft ein Probekörper \[A\]. Gespeicherte Ergebnisse behalten ihre Filterregel; die Regel steht in der Kennung, ein Fortsetzen mit anderer Regel wird gemeldet.

**Kein Brückenterm in der Optimierung** (Nutzer, 30.11.2026). Der Überhangfilter ist der von Langelaar (2017) ohne Erweiterung: Jedes Element muss von unten im Überhangwinkel gestützt sein. Der frühere Brückenterm (29.11.2026) ist entfernt. An drei Bauteilen gemessen (Fontblock, Halter1, x\_achse\_test) war das Ergebnis ohne ihn 0,3 bis 4,5 % weicher, hatte aber ein Drittel bis ein Zehntel der ungestützten Fläche und rechnete bei großen Teilen in der halben Zeit. Der Brückenterm erzeugte Absätze an Unterseiten; die Zusatzbedingung „eine Richtung je Brückenfläche“ machte das Ergebnis von Rundungen abhängig (Fontblock 60 bis 127 N·mm). Der Code liegt in Git (letzter Stand 88a722c). Die **Brückenlänge** bleibt als Eingabe für die Prüfung am Netz wie im Slicer (nächster Absatz).

Eigenschaften: smin und smax sind monoton steigend; die Sensitivitäten der Nachgiebigkeit bleiben negativ (Voraussetzung für den OC-Vergleich in M2). Die Sensitivitäten laufen rückwärts durch die Schichten, von ξ über Stütz zu ρ.

**Prüfung am Netz wie im Slicer.** Grundlage ist der Quellcode von PrusaSlicer (Stand 21.09.2026) und OrcaSlicer (Stand 02.10.2026). Nach dem Wiedereinsetzen der CAD-Teile wird das Netz im Druckkoordinatensystem in Schichten der eingegebenen Schichthöhe h\_s geschnitten, also in Ebenen senkrecht zur Druckrichtung (Polygone je Schicht). Je Schicht:

- **Ungestützte Fläche:** Schnittfläche minus die um h\_s · tan θ\_w vergrößerte Schnittfläche der Schicht darunter (θ\_w wirksamer Überhangwinkel). Die erste Schicht liegt auf dem Bett. Eine Mindestlänge gibt es nicht; auch die Slicer behandeln jede Fläche, die in der Luft hängt, als Brückenfläche \[Q\].
- **Brückenrichtung** wie in PrusaSlicer: Ist die Fläche rundum verankert, quer zur längeren Hauptachse (kürzeste Brückenlinien); sonst die Richtung mit den wenigsten Linienenden in der Luft \[Q\].
- **Verankerung** wie in OrcaSlicer: Testlinien in Brückenrichtung im Abstand einer halben Voxelkante müssen an beiden Enden auf gestütztem Material der Schicht darunter liegen. Ist nur ein Ende gestützt, ist es ein Überhang, keine Brücke \[Q\].
- **Länge** wie in OrcaSlicer („Max bridge length“, dort Standard 10 mm): Eine Brücke ist zulässig, wenn ihr umschließendes Rechteck in beiden Achsrichtungen kürzer als L ist \[Q\].
- **Meldungen** mit Schicht und Ort: zu lange Brücken und ungestützte Flächen ohne zweite Verankerung (brauchen Stützmaterial).

**Was schon das Originalteil hat, ist ein Hinweis (Nutzer, 30.12.2026; `trenne_vorgegebene`).** Runde Augen auf dem Bett, Decken von Bohrungen und Senkungen kann die Optimierung nicht ändern. Dieselbe Prüfung läuft deshalb auch am Originalteil in derselben Lage. Eine Stelle gilt als vorgegeben, wenn sie zu 90 % \[A\] auf einer beanstandeten Stelle des Originals liegt (höchstens eine Schicht höher oder tiefer, um eine Schichthöhe erweitert), höchstens eine Schichthöhe weiter spannt und nicht von einer Brücke zum einseitigen Überhang wurde. Sie steht im Bericht und zählt nicht im Urteil. Sind Stützen erlaubt, zählt weiter jede Stelle, denn dann geht es um den Stützbedarf.

Werkzeuge: trimesh zum Schneiden, shapely für Vergrößern, Differenz und Hauptachsen \[A\]. Dieser Schritt ist nicht ableitbar und dient nur der Kontrolle; die Optimierung kennt keine Brücken. \[Q\] heißt: im Quellcode der Slicer nachgelesen.

### Mindestgröße

Start: anisotroper Dichtefilter mit Projektion (Gewicht siehe „Mathematische Festlegungen“); der Filterradius in der Schichtebene ist die Stellgröße und folgt aus dem Mindestdurchmesser. Ein Mindestabstand zwischen Strukturen ist keine Nutzereingabe. Die robuste Formulierung mit erodiertem, mittlerem und dilatiertem Entwurf (Fernández et al. 2020) \[L\] ist als reduzierte Fassung b1n gebaut (`optimize/robust.py`, Beschreibung weiter unten im Abschnitt); Höchstgröße und Mindestabstand gemeinsam sind nicht gebaut.

**Isotroper Modus (Entscheidung des Nutzers, 22.11.2026):** Dort gibt es **keine Fertigungsfilter und keine Mindestgrößen**, die man sieht oder einstellt: keinen Überhang- oder Brückenfilter, keine Mindestdicke, kein b1n, und Konsole, Bericht und Prüfansicht nennen keinen Filterradius. Der **Dichtefilter bleibt als reine Numerik** in der Kette (Radius aus der Voxelkante, in allen Achsen gleich, Rechenuntergrenze 3 Voxelkanten): Ohne ihn zerfiel das Ergebnis am Beispiel `isotrop_kragarm` in Schachbrettmuster und Voxelsäulen, das Netz bestand aus 36 losen Teilen (Messung vom 22.11.2026 in `docs/arbeitsstand.md`). [A]

**Reduziert robuste Formulierung (Variante b1n; Entscheidungen vom 03., 04. und 07.11.2026).** Bis zur Umschaltung läuft die Kette wie oben. Ab der Umschaltung gilt: Nachgiebigkeit und, soweit aktiv, der Versagensindex werden am **erodierten** Entwurf gebildet (seit 28.11.2026, Nutzerentscheidung: das **gedruckte** Teil erodiert -- mittlerer Entwurf mit η = 0,5 durch den Überhangfilter, dann noch einmal Dichtefilter und Projektion mit η = 0,75, Zonenmaske; interne Programmkonstante `b1n_gedruckt_erodieren`. Vorher Projektion mit η = 0,75, danach Überhangfilter: Am Fontblock riss dabei über eine Kaskade durch die Schichten der ganze Lastweg, alle 2.095 Lastknoten lose, und b1n schaltete nie ein, `spikes/b1n_lastweg_untersuchen.py`; eine FE-Lösung je Iteration); das Volumen wird am **dilatierten** Entwurf gebildet (Projektion mit η = 0,25, **ohne** Überhangfilter) und gegen die Schranke V\*\_dil = V\* · V\_dil / V\_int gehalten (Fernández et al. 2020, Gl. 13 \[L\]; V\_dil und V\_int aus dem Zustand bei der Umschaltung, danach **jede Iteration** nachgeführt; bis 29.11.2026 alle 10 Iterationen: Kurz nach dem β-Sprung gesetzt, lag die Schranke am Fontblock rund 1,5-fach zu hoch, das gedruckte Volumen lief auf 0,31 statt 0,20 und brach danach ein; jede Iteration nachgeführt hält es ab Iteration 57 bei 0,199 bis 0,201, c des gedruckten Teils 62,8 statt 122,6 N·mm). Der Verzicht auf den Überhangfilter beim dilatierten Volumen ist eine Näherung \[A\] (gemessen am Beispielbauteil bei 1 mm: Abweichung gegen das genaue Volumen −0,3 % bis +0,02 %); das genaue Volumen wird im Nachweis und im Bericht ausgewiesen. Der Filterradius bleibt R\_xy = d\_min / 0,59. **Umschaltung \[A\]:** an der ersten Fortsetzungsstufe mit p = 3 und β ≥ 4, sobald der Grauanteil (Mittel von 4ρ(1 − ρ), gedruckte Dichte vor der Zonenmaske, wie in `verlauf.jsonl`) höchstens 0,30 beträgt; die Schwelle 0,30 ist eine interne Konstante und steht im Bericht. Wird sie bis zum Ende nicht erreicht, bleibt der Lauf in der Kette ohne b1n, und der Bericht sagt es. Grund: Am Beispielbauteil (1 mm, 270.525 aktive Elemente) beseitigt b1n die dünnen Stellen nur, wenn es bei ausgereiftem Entwurf beginnt (Umschaltung bei Iteration 50, Grauanteil 0,28: Netzfläche unter 3 mm 0,13 % gegen 0,74 % ohne b1n); bei Iteration 25 (Grauanteil 0,59) sind es 0,64 %, bei Iteration 10 0,95 % (Messungen vom 07.11.2026). Der Preis ist c binär +7 % gegenüber der Kette ohne b1n \[A: ein Bauteil, ein Lauf je Punkt\]. Der Wert zwischen Iteration 25 und 50 ist nicht gemessen; die Wahl 0,30 stützt sich auf den einen gemessenen Punkt. **Schalter:** `fuehre_lauf_aus` rechnet standardmäßig **ohne** b1n (`mindestgroesse_robust=False`), damit die v0-Bezugsläufe der Messungen und die Tests unverändert bleiben; `rechne_projekt` und die Nachrechnung schalten es ausdrücklich ein. Bei Nachrechnung und Stufenlauf wird V\*\_dil neu gesetzt (`Umschaltzustand.neue_schranke`), die Umschaltung bleibt erhalten. **Zusammenhang vor der Umschaltung (17.11.2026):** Ist der Grauanteil klein genug, bildet die Schleife zuerst den erodierten Entwurf und prüft, ob jeder belastete Knoten über Flächennachbarn (6er) mit Dichte über `umschalt_zusammenhang` = 0,5 (der Binarisierungsschwelle) an ein Lager oder Federlager anschließt (`lastweg_unterbrochen`). Wenn nicht, wartet die Umschaltung eine Iteration und prüft erneut; die Zahl der Wartezeiten steht im Zustand (`verschoben`), im Checkpoint und in der Meldung. Grund: Am Kopfhalter (1,75 mm, 599.950 Elemente) hing in Iteration 50 ein Lastgebiet (1.159 Elemente) im erodierten Entwurf an keinem Lager; Mehrgitter und AMG-Rückfall scheiterten, der Lauf brach nach rund 40 Minuten ab. Die Schwelle 0,5 ist eine interne Programmkonstante (im Bericht unter „Zusammenhang vor der Umschaltung"), sie folgt der Binarisierung und ist nicht an einem zweiten Bauteil geprüft [A]. Eine Last, die nur an Elementen unter der Schwelle angreift, gilt als nicht getragen. Bleibt der Zusammenhang bis zum Ende aus, läuft der Lauf in der Kette ohne b1n, und die Meldung sagt es.

### Festigkeit

- Spannungen werden im Druckkoordinatensystem aus σ\_e = C\_0 B u am Elementmittelpunkt gebildet; der Versagensindex steht im Abschnitt „Mathematische Festlegungen“.
- **Lastanbindung nach Binarisierung (21.11.2026):** Vor der Voxel-Festigkeitsprüfung und dem Voxel-Spannungsbild wird je Lastfall geprüft, ob jeder Knoten mit Auswahlkraft an mindestens ein verbleibendes Materialelement anschließt. Fehlt dort Material oder greift die Last an einem losen Teil an, wird die jeweilige Voxelprüfung mit einer verständlichen Meldung abgebrochen. Kräfte werden nicht still entfernt: Lastknoten ohne Material werden auf tragende Materialknoten umgelegt (nächster Absatz); gelingt das nicht, bricht die Voxelprüfung ab, und der unabhängige Netznachweis darf weiterlaufen. Dichteabhängige Volumenlasten werden auf dem verbliebenen Material gebildet. Grund: An Wippe und Wandwinkel dominierten wenige Lastknoten im numerischen Ersatzmaterial die Voxel-Nachgiebigkeit; Messung in `docs/arbeitsstand.md`. Die Abdeckungsanzeige je Auswahl bleibt eine gesonderte geometrische Information.
- **Umlegung unangebundener Knotenlasten (21.11.2026, Vorschlag aus der Rückfrage angenommen):** Je Lastfall werden die Kräfte der Knoten ohne Materialanbindung durch Kräfte auf tragende Materialknoten innerhalb von 3 Elementkanten (`UMVERTEILUNG_REICHWEITE`, Programmkonstante) ersetzt. Gesamtkraft und Gesamtmoment (um den Schwerpunkt der umgelegten Knoten) bleiben exakt erhalten (sechs Gleichungen); unter allen Lösungen gilt die mit kleinster gewichteter Quadratsumme `sum_j (1 + (d_j/h)^2) |g_j|^2`, d_j = Abstand zum nächsten ursprünglichen Lastknoten. Ist kein tragender Knoten in Reichweite oder lassen sich Kraft und Moment dort nicht darstellen (Restabweichung über 1e-9 relativ), bricht die Prüfung ab. Die Zahl der umgelegten Knoten steht in `Festigkeitspruefung.umverteilte_lastknoten`. [A] Die Wahl von Reichweite und Gewicht ist nicht an Messungen geprüft; die Umlegung ändert die lokale Spannung an der Lasteinleitung, die ohnehin aus der Bewertung ausgenommen ist.
- Im Nachweisschritt gilt das binarisierte Ergebnis (Dichte über der Schwelle gleich 1). Die Schwelle ist die des fertigen Netzes (aus der Schwellenkorrektur auf das Zielvolumen, sonst 0,5); dieselbe gilt für Spannungsbild und Abdeckung der Lager- und Kraftflächen, damit alle drei dasselbe Bauteil zeigen wie das Netz (27.11.2026; vorher schnitten Spannungsbild und Abdeckung fest bei 0,5). Zwischendichten werden dort nicht bewertet. Bewertet wird das Maximum des Index aus geglätteten Spannungen (Mittel über das Element und seine Nachbarn) außerhalb der Lasteinleitungszonen; Lasteinleitungszone sind die Elemente der Lager- und Kraftauswahl plus zwei Elementlagen darum \[A\]. Entschieden wird mit dem mittleren Materialwert und dem Sicherheitsfaktor; überschreitet der Index mit dem niedrigen Wert die Grenze, erscheint eine Warnung \[A\].
- In der Schleife (Teil der Engine): Spannung je Element σ\_e = ρ\_e^q · C0 B u\_e mit gedruckter Dichte ρ\_e und q < p (Startwert q = 0,5 bei p = 3), damit leere Elemente keine Scheinspannungen erzeugen \[L\]. Die Moden des Versagensindex werden geglättet: positiver Teil max(s, 0) ≈ ½(s + √(s² + ε²)), Wurzeln mit + ε², größte und kleinste Hauptspannung in der Schichtebene über die geschlossene 2×2-Formel (ε = 1e-3 der jeweiligen Festigkeit \[A\]). Je Lastfall k gilt eine Bedingung G\_k = c\_k · (Σ\_e Σ\_m g\_e,m^P)^(1/P) ≤ 1 mit P = 8 über alle aktiven Elemente außerhalb der Lasteinleitungszonen; g ist Spannung durch zulässige Festigkeit (mittlerer Materialwert geteilt durch den Sicherheitsfaktor). c\_k ist die adaptive Normierung nach Le et al. (2010): Sie wird je Iteration gedämpft (α = 0,5) so nachgeführt, dass G\_k dem Maximum entspricht \[L\]. In der Ableitung gilt c\_k als Konstante \[L\]. Sensitivität: je Lastfall eine adjungierte Lösung K λ\_k = −∂G\_k/∂u mit derselben Faktorisierung; dG\_k/dρ\_e = ∂G\_k/∂ρ\_e (über ρ\_e^q) + λ\_kᵀ (∂K/∂ρ\_e) u\_k. Optimierer ist MMA mit Volumen- und Festigkeitsbedingungen. Die Bedingung gilt ab der ersten Iteration; β wird wie sonst fortgesetzt \[A\].

### Nachbearbeitung

Schwelle per Bisektion so, dass das Netzvolumen dem Zielvolumen plus dem Voxelvolumen der geschützten Zonen entspricht (das Dichtefeld enthält die festen Elemente mit Dichte 1). Isofläche per Marching Cubes (scikit-image), Taubin-Glättung (trimesh; weniger Schrumpfung als Laplace-Glättung \[L\]), Reparatur (pymeshfix), Netzprüfung (wasserdicht, Mindestdurchmesser je Schicht per 2D-Distanztransformation: Merkmale, deren größter Innenkreis unter dem Mindestdurchmesser liegt, werden mit Ort gemeldet), Boolean mit dem CAD: Ergebnis = (Netz ∪ (CAD-Körper ∩ geschützte Bereiche)) ∩ CAD-Körper \[A\]; so bleiben Bohrungen, Aussparungen und Außenkanten exakt, Masse aus dem fertigen Netz. **Nachstellen auf das fertige Netz** (27.11.2026): Das Einsetzen der CAD-Geometrie schneidet den Überstand des geglätteten Netzes über die CAD-Hülle ab und setzt die exakten Zonen ein; das verschob das Volumen nach der Schwellensuche (Test 1 V1 −0,72 %, Wandwinkel2 +0,34 %). Weicht das fertige Netz um mehr als 0,1 % vom Ziel ab (`VOLUMEN_TOLERANZ`), wird die Schwelle mit verschobenem Ziel neu gesucht und die CAD-Geometrie neu eingesetzt, höchstens dreimal (`NACHSTELLRUNDEN`, Sekante über Ziel und fertiges Volumen); ein Versuch, der nicht näher kommt, wird verworfen. Die so gefundene Schwelle gilt auch für Festigkeitsprüfung, Spannungsbild und Abdeckung. Gemessen: Test 1 −0,000 % nach zwei Runden (+28 s), Wandwinkel2 +0,099 % nach einer (+8,5 s).

### Numerische Fallstricke

- Schachbrettmuster und Netzabhängigkeit: der Filter ist Pflicht, nicht Option.
- Graue Bereiche und lokale Minima: Fortsetzung von p und β, kein Sprung.
- Filter am Rand des Entwurfsraums normieren, sonst entsteht ein Randeffekt; geschützte Zonen sind nicht Teil des Filters.
- Einheiten nur an den Schnittstellen umrechnen; intern überall mm-t-s-N-MPa.

## FDM-Physik und Material

**Die Anisotropie steckt in der Festigkeit.** Die Steifigkeit ändert sich mit der Richtung im Beispiel nur um rund 6 % \[R\], und gedruckte Teile zeigen teils nahezu isotrope Steifigkeit bei stark richtungsabhängiger Festigkeit \[L\]. Eine orthotrope Steifigkeit allein verändert die Form deshalb kaum; die Schichtschwäche wirkt über die Festigkeitsbedingung in der Optimierung, die Prüfung am Ergebnis und die Druckausrichtung. Festigkeitsbasierte Topologieoptimierung mit Tsai-Wu oder Hoffman existiert in der Literatur, auch kombiniert mit Baurichtung \[L\]; eine Masterarbeit mit aggregiertem Tsai-Wu-Index fand bei einfachen Testfällen keinen Vorteil gegenüber steifigkeitsbasierter Optimierung, wohl aber bei scharfen Ecken \[L\].

**Überhang.** Der maximale Überhangwinkel ist eine Nutzereingabe; welcher Winkel auf dem eigenen Drucker geht, legt der Nutzer fest. Die Endkontrolle übernimmt der Slicer am fertigen STL.

**Weitere Punkte.**

- PLA ist in Zug steifer, in Druck fester; der Festigkeitsnachweis nutzt getrennte Zug- und Druckwerte \[L\].
- Der kleinste Durchmesser in XY ist eine Fertigungsgrenze, keine Festigkeitsgrenze; der Nutzer legt ihn fest.
- Innerhalb einer Schicht gilt das Material als richtungsunabhängig. Eine Studie findet die Anisotropie zwischen den Schichten stärker als innerhalb der Schicht \[L\]; das stützt diese Vereinfachung. Bahnen, Wände und Füllung kommen in Version 2 bis 3.
- Eigenspannungen, Verzug und Kriechen sind nicht Teil des Modells.

### Material

Profildatei je Material; der Nutzer legt sie selbst an.

- **Steifigkeit:** E1 = E2, E3, ν12, ν13, G13. G13 muss gemessen werden.
- **Festigkeit:** X\_t, X\_c (Schichtebene), Z\_t, Z\_c (quer zu den Schichten), S (Zwischenschichtschub). S besser per Scherprobe als aus Z\_t ableiten: Z-Zugproben streuen stark und versagen oft schlecht \[L\].
- **Z-Festigkeit:** Hersteller nennen 86 bis 89 % der XY-Festigkeit (Bestwerte unter Herstellerbedingungen), unabhängige Literatur 50 bis 55 % (schwach belegt). Ein früheres PETG-Datenblatt nannte 47, 50 und 30 MPa in x, y, z \[L\]. Maßgeblich sind eigene Messwerte des Nutzers.
- **Datenblattwerte** stammen oft aus Spritzgussproben; belastbar sind nur Werte aus Druckproben mit denselben Druckeinstellungen wie das spätere Teil \[L\]. Dazu Dichte, Schichthöhe der Prüfkörper und Datenqualität in drei Stufen.
- **Sicherheitsfaktor:** wird im Materialprofil eingestellt (Voreinstellung 2,0 \[A\]; Profildatei oder Material-Dialog der GUI), gehört nicht zu den Eingaben der Studie und wird in der Prüfansicht und im Bericht ausgewiesen. Intern zählt nur die zulässige Spannung. Die Struktur wird mit niedrigem, mittlerem und hohem Wert für Z-Festigkeit, Schubfestigkeit und G13 nachgerechnet; niedriger und hoher Wert ergeben sich aus der Streuung im Profil, die Auslastung erscheint als Bereich.

## Geometrie-Ausgabe

Die Dichte wird über einen Schwellwert (passend zur Zielmasse) zur Isofläche, geglättet und als Netz geprüft. Anschließend werden Bohrungen und Anschlussflächen aus dem CAD wieder eingesetzt, weil die Voxelisierung ihre Durchmesser verfälscht. Ausgabe ist ein STL zum Drucken.

- **Isofläche:** Marching Cubes (etwa in scikit-image). `manifold3d` wirbt mit einer Level-Set-Funktion, die Marching Cubes deutlich verbessert, und mit garantiert manifold Ausgabe \[L, Herstellerangabe\]; ob das für dein Dichtefeld gilt, klärt Spike D in M0.
- **Netzprüfung:** Mindestdurchmesser in der XY-Ebene und Brückenlänge werden am Netz gemessen, nicht an der Dichte. Dünne Stege, Löcher im Netz und Treppenflächen sind die erwarteten Fehler.
- **STEP:** Aus einem Netz entsteht kein brauchbares CAD-Modell. Für die Weiterarbeit im CAD wird das Netz importiert; Fusion 360 kann Netze einlesen \[A\].
- **Masse** und Volumen stammen aus dem fertigen Netz.

## Nachweis

Drei Ebenen:

| Ebene | Inhalt | Zweck |
| --- | --- | --- |
| 1 analytisch | Kragbalken F·L³/(3EI), Hexaeder-Patchtest, MBB-Benchmark | Entwicklungstests bei jeder Änderung |
| 2 eigenes Voxel-FE | Vergleich mit CalculiX auf demselben Modell (Würfel, Kragbalken, Bauraumblock mit Last) | Verifikation des eigenen Lösers |
| 3 Volumen-FEM | Tetraedernetz des geglätteten Endnetzes (fTetWild), quadratische Tetraeder in scikit-fem; CalculiX 2.23 als Gegenprobe | Nachweis am tatsächlichen Bauteil |

**Ebene 3.** Alle Lastfälle, Lasteinleitung über verteilende Kopplung (\*DISTRIBUTING COUPLING) oder kosinusförmige Bolzenpressung, mit derselben Verteilung wie im eigenen FE. Material über `*ELASTIC, TYPE=ENGINEERING CONSTANTS` mit der Reihenfolge E1, E2, E3, ν12, ν13, ν23, G12, G13 / G23 sowie `*ORIENTATION`. `TYPE=ORTHO` erwartet dagegen Steifigkeitsterme (D1111, D1122, …); eine Verwechslung wirft keinen Fehler und liefert falsche Ergebnisse. Im Forum endete ein Lauf mit dem Abaqus-Schlüsselwort `TYPE=ORTHOTROPIC` ohne Meldung und ohne Ergebnisdatei \[L\]. Gegenprobe (Spike C): ein Würfel mit E1 = E2 = E3 reproduziert das isotrope Ergebnis.

**Lager und Last am Tetraedernetz.** Dieselben Auswahlobjekte wie im Voxelmodell. Zur Auswahl gehören die Randfacetten des Netzes, deren Mittelpunkt höchstens 0,5 mm von ihr entfernt liegt (interne Programmkonstante `RAND_TOLERANZ_MM`, unabhängig von der Voxelkante). Das Lager sperrt alle Knoten dieser Facetten (Ecken und Kantenmitten) in den gewählten Richtungen (Standard: allen drei; beim Bolzenlager radial, axial, tangential, siehe dort), keine inneren Knoten; ein Federlager wirkt als Flächenfeder auf denselben Facetten; die Last wird über dieselben Facetten integriert. Trifft eine Auswahl keine Randfacette, wird der Nachweis mit Meldung nicht gerechnet. Begründung, gemessen (`docs/arbeitsstand.md`, Abschnitt „Lagerregel, eigenes Gitter-Netz und Verkaufsfrage"): Die frühere Regel sperrte alle Knoten im Band der Voxelkante, auch innere; das Ergebnis hing dann stark von der Toleranz ab, und je nach Vernetzer wurden verschieden viele Knoten geklemmt. Mit der Facettenregel ändert 0,5 gegen 0,3 mm die Nachgiebigkeit um 0,1 bis 0,2 %. Gemessen an einem Bauteil bei 1 mm Voxelkante; dass das Band für andere Bauteile und gröbere Häute genügt, ist \[A\].

**Vernetzer.** Das Tetraedernetz des Nachweises erzeugt fTetWild (Paket `pytetwild`, MPL-2.0, im selben Prozess; `validation/ftetwild.py`), seit dem 01.11.2026 statt Gmsh (GPL-2+, sperrt den Verkauf). fTetWild vernetzt die Oberfläche neu und hält ihre Randknoten innerhalb einer Hülle von `HUELLE_RELATIV` = 0,001 der Diagonale des Begrenzungsquaders (interne Programmkonstante, im Bericht); das Volumen stimmt deshalb nur auf diese Hülle, nicht exakt. Die Tetraeder werden vor der Rechnung einheitlich positiv orientiert. fTetWild ist nicht deterministisch und bietet keinen Startwert an: Dieselbe Haut ergibt bei jedem Aufruf ein anderes Netz; gemessen am Bauteil aus `examples` (1 mm Voxel, Kante 2 mm, drei Läufe, 01.11.2026) streut die Nachgiebigkeit um 0,16 %, die Auslastung um 0,9 %. Vor dem Vernetzen wird die Haut auf die Nachweiskante vergröbert (`validation/netz_vergroebern.py`, eingeführt für Gmsh); mit fTetWild ist das am Bauteil gemessen nicht mehr nötig (gleiche Laufzeit des Vernetzers, Ergebnis in der Streuung), bleibt aber im Ablauf (entschieden 11.11.2026: mit Abschwächungsstufen und Rückfall auf das unveränderte Netz, siehe „Nachweis am Netz: Vergröberung mit Rückfall“).

**Netz und Warnung, interne Programmkonstanten** (`validation/am_netz.py`, im Bericht unter „Interne Konstanten" mit dem Wert des Laufs): Die Tetraederkante des Nachweises ist die Voxelkante, aber nie feiner als `NACHWEIS_MINDESTKANTE_MM` = 2,0 mm (gemessen: Genauigkeit von 1,5 bis 4 mm flach, 1,25 mm sprengt den Speicher). Die Tetraeder sind quadratisch (`ORDNUNG` = 2), lineare sind bei Biegung zu steif. Vor dem Nachweis misst der Lauf den kleinsten Abstand eines Eckpunkts des fertigen Netzes zu jeder Lager- und Kraftauswahl und warnt (und beanstandet) ab `ANTEIL_VOXELKANTE` = 0,5 Voxelkanten. Die Warnung misst das gedruckte Teil (erreicht es die Auswahl nach Binarisierung und Glättung noch?), nicht den Nachweis; sie ist unabhängig von `RAND_TOLERANZ_MM` und gilt auch ohne Nachweis. Scheitert der Nachweis am Band (Haut weiter als `RAND_TOLERANZ_MM` von der Auswahl), meldet er das selbst, mit Toleranz und Abhilfe. Ein weiteres Band ist gemessen schlechter (`spikes/rand_regel_vergleich.py`, Facettenregel, Nachgiebigkeit am Bauteil bei 3 mm Netz, Band 0,3 / 0,5 / 0,75 / 1,0 / 1,5 mm): Gmsh 8,383 / 8,377 / 8,264 / 8,244 / 8,227, fTetWild 9,059 / 9,040 / 8,963 / 8,878 / 8,797; ab 0,75 mm verschiebt sich die Nachgiebigkeit um 0,9 bis 2,7 %.

**Abschneiden an der Bettebene** (`postprocess/netz.py`, interne Programmkonstante `BETT_VERSATZ_MM` = 1e-3 mm): Bleibt der Schnitt genau auf der Bettebene offen (Knoten nach der Glättung bei z ≈ 1e-8 auf der Ebene; gemessen 17.11.2026 am 1-mm-Ergebnis, Schwelle 0,5, 34 offene Kanten), wird ein zweiter Schnitt `BETT_VERSATZ_MM` darunter gemacht und alles darunter auf die Ebene gesetzt. Gemessen: 1e-5 half nicht immer, 1e-4 bis 1e-2 mm gaben bei allen geprüften Schwellen ein geschlossenes Netz. Fälle, die schon geschlossen sind, bleiben unverändert.

**Löser des Nachweises** (`validation/tetraeder_fe.py`, vom Nutzer am 07.11.2026 entschieden): `automatisch` nimmt PARDISO, wenn `pypardiso` installiert ist, sonst CG mit AMG (pyamg smoothed aggregation mit dessen Vorgaben, Starrkörpermoden als Nahnullraum, auf der kondensierten Matrix); SuperLU ist nur noch ausdrücklich wählbar (`superlu`), weil es am Beispielbauteil bei 1 mm Voxelkante (2-mm-Nachweisnetz, 827.361 freie Freiheitsgrade) den Speicher sprengte. Seit dem 26.11.2026 mit dieser pyamg-Hierarchie als Vorkonditionierer, aber auf dem feinsten Niveau parallel geglättet (`fem.loeser.ParallelerAmgLoeser`, Jacobi-Polynom vom Grad `NACHWEIS_GLAETTUNGSGRAD` = 1; Wandwinkel2: Lösen 194,5 auf 47,4 s bei gleicher Nachgiebigkeit). **Seit dem 17.12.2026 p-Mehrgitter (Nutzerentscheidung):** Das quadratische Netz wird nur noch geglättet; die Grobkorrektur rechnet mit linearen Ansätzen auf den freien Eckfreiheitsgraden (Kantenmitte = Mittel der beiden Ecken, Grobmatrix P^T K P), und nur diese kleine Matrix bekommt den pyamg-Aufbau (`fem.loeser.PMehrgitterLoeser`, `tetraeder_fe.eckenuebertragung`; am Nachweis des U-Halters 0,29 statt 2,03 Mio. Unbekannte). Toleranz und Prüfung am echten Residuum sind unverändert. Interne Programmkonstanten, im Bericht: `ITERATIV_TOLERANZ` = `STANDARD_TOLERANZ` = 1e-8 (echtes Residuum höchstens 10 · 1e-8), `ITERATIV_MAXIT` = 2000 (bis 26.11.2026: 500; der Fontblock brauchte 676 Schritte bei stetiger Konvergenz) und `NACHWEIS_GLAETTUNGSGRAD` = 1. Gemessen (`spikes/tet_amg_nachweis.py`): gegen SuperLU am 4-mm-Netz Nachgiebigkeit 3e-12, Auslastung 2e-11 relativ gleich, 136 Schritte; am 2-mm-Netz 122 Schritte in 102 s, Prozessspitze 9,7 GB (im Zusammenbau, nicht im Löser). Kommt das CG nicht an, bricht der Nachweis mit Meldung ab, ohne Rückfall auf SuperLU. Verwendetes Verfahren, Schritte und Restresiduum stehen im Bericht. Dass 2000 Schritte für alle Bauteile genügen, ist \[A\]; gemessen sind 108 bis 676.

**Auswertung.** Dieselbe Festigkeitsformel wie in der Optimierung, aus dem Spannungstensor je Element. Die Maximalspannung an Bohrung und Kante hängt vom Netz ab; deshalb gilt eine feste Auswertevorschrift (Mittelung oder Abstand zur Singularität). Festgelegt (Nutzerentscheidung 30.11.2026, ersetzt die vom 28.11.2026): bewertet wird die **gemittelte Knotenspannung an der Oberfläche**. Bei quadratischen Tetraedern ist die Dehnung im Element linear; die Spannung an den vier Ecken folgt exakt aus der Lösung. Je Knoten wird sie volumengewichtet über die angrenzenden Tetraeder gemittelt, die Festigkeitsformel am Knoten ausgewertet und der Höchstwert über die Randknoten genommen. Ein Knoten zählt nur, wenn alle angrenzenden Tetraeder außerhalb der Ausnahmezone um Lager und Kraft liegen (sonst trägt die Singularität des starr gehaltenen Lagers in die Knoten am Zonenrand). Grund, gemessen (`docs/arbeitsstand.md`, 30.11.2026): Der Wert in der Elementmitte lag an der Platte mit Loch gegen Heywood bei Kerbradius/Netzkante 1 bis 5 um 4 bis 13 % unter der Kerbspitze, an einer Hohlkehle 8 bis 19 % unter dem feinsten Netz, weil die Spitze an der Oberfläche liegt und die Elementmitte darunter; die Knotenspannung liegt an der Bohrung bei −1 bis +5 %, an der Hohlkehle bei −2 bis −7 % gegen das feinste Netz. An den Bauteilen streut sie zwischen Vernetzungen um ±3 bis ±10 % \[A\]; an scharfen Innenkanten ist jede Auswertung netzabhängig. Der Bericht nennt die Genauigkeit. (Bis 28.11.2026 wurde im Radius der Voxelkante geglättet, 11 bis 21 % unter der Kerbspitze; vom 28. bis 30.11.2026 galt der Wert je Tetraeder ohne Glättung.) Die Spannungsansicht zeigt weiter den Wert je Tetraeder. Beulen mit `*BUCKLE`: Die lineare Analyse überschätzt die Tragfähigkeit und bekommt denselben Abschlag wie die Festigkeiten.

**Verformung und Lagerkräfte (Nutzer, 22.12.2026; `validation/lagerkraefte.py`).** Aus derselben Lösung gibt der Nachweis je Lastfall die größte Verschiebung |u| über alle Netzknoten in mm mit Ort an, und je **Lagerstelle** (jede Auswahl eines Lagers einzeln, also jede Schraube) die Kraft des Bauteils auf das Lager in N und das Moment um die Mitte der Stelle in N·mm, alles in CAD-Koordinaten. Die Mitte ist der Flächenschwerpunkt, bei einer Bohrung auf deren Achse gelegt; dort steht zusätzlich der Anteil längs und quer zur Achse. Gerechnet wird f − K u an den gesperrten Freiheitsgraden (Lager, Bolzenlager), beim Federlager Federmatrix mal Verschiebung. Eine gesperrte Richtung eines Knotens zählt bei der ersten Stelle, die sie sperrt; teilen sich zwei Stellen welche, steht das im Bericht. **Kontrolle:** Kraft- und Momentensumme aller Lager müssen die der Last auf 0,1 % ergeben (`SUMME_TOLERANZ`), sonst steht eine Meldung statt der Zahlen. Ein Urteil gibt es nur mit der Verformungsgrenze des Nutzers (Abschnitt „Eingaben und Zielvorgabe“): Es vergleicht die größte Verschiebung an den Flächen mit Kräften oder Punktmassen mit der Grenze und nennt darüber Wert, Lastfall und Ort als beanstandet. Ohne sie bleibt es bei den Zahlen: Wie viel Verformung erlaubt ist, weiß nur der Nutzer. Grenzen, im Bericht genannt: starre Lager, keine Schraubenvorspannung, kurze Belastung bei Raumtemperatur, lineare Rechnung.

**Schiefstellung belasteter Bohrungen (Nutzer, 28.12.2026; `validation/bohrungen.py`).** Aus derselben Lösung gibt der Nachweis je Lastfall und je Bohrung, an der eine Kraft oder Punktmasse angreift, den Winkel an, um den sich ihre Achse gegen die unbelastete Lage neigt, und um wie viel sich ihre beiden Enden dadurch gegeneinander verschieben (Winkel mal Länge). Der Bewegung der Bohrungswand wird die nächste starre Bewegung angepasst (kleinste Quadrate, nach Fläche gewichtet); gezählt wird ihre Drehung quer zur Achse, örtliches Ovaldrücken also nicht. Zylinder, die außen liegen (Zapfen, Wellen), zählen nicht. Ab der internen Programmkonstante `SCHIEF_AB_GRAD` = 0,5° steht ein Hinweis dabei \[A\]; ein Urteil gibt es nicht, weil das zulässige Maß am Bolzen und an seinem Spiel hängt.

**Resonanzfrequenzen (Nutzer, 22.12.2026; `validation/resonanz.py`).** Nur auf Wunsch (`resonanzfrequenzen`, Anzahl 1 bis 20, Voreinstellung aus) und nur mit dem Nachweis: Am selben Tetraedernetz wird K φ = ω² M φ gelöst, f = ω / 2π, von der niedrigsten Frequenz an. K, Lager und Federn sind die des Nachweises; ein Bolzenlager gilt dabei als ringsum anliegend, weil Schwingungen eine lineare Rechnung sind \[A\]. M ist die konsistente Massenmatrix (Dichte des Materialprofils) plus je Punktmasse m Σ D\_d D\_d^T; D\_d ist die Lastverteilung einer Einheitskraft im Schwerpunkt der Masse, wie bei ihrer statischen Last. Verfahren: Block-Lanczos mit zwei Vektoren (symmetrische Bauteile haben je Frequenz zwei Schwingungen) und dem Mehrgitter des Nachweises. Interne Programmkonstanten: `LOESERTOLERANZ` = 1e-4 je Lösung, `FORMTOLERANZ` = 1e-3 (Residuum je Eigenwert; der Fehler der Frequenz ist etwa das Quadrat). Ausgegeben werden Frequenz und Massenanteil je CAD-Achse: (φ^T M r\_d)² / Gesamtmasse mit φ^T M φ = 1. **Kein Urteil ohne Frequenzbereich:** Die Frequenzen gehören zum Bauteil; ob eine stört, hängt davon ab, was es anregt. Scheitert die Rechnung oder lässt sich das Bauteil mit seinen Lagern noch als Ganzes bewegen, steht der Grund im Bericht, und der Nachweis gilt weiter. Grenzen: starre Lager (echte Frequenzen liegen tiefer), keine Dämpfung und kein Ausschlag, keine Versteifung durch Vorspannung, Punktmasse ohne Drehträgheit; ein Halbmodell mit Symmetrielager findet nur die spiegelgleichen Schwingungen. **Punktmasse, die ihre Flächen starr verbindet (Nutzer, 22.12.2026):** Mit `verbindet_starr: true` (Voreinstellung nein) bewegen sich alle Knoten der Auswahl einer Punktmasse als ein starres Stück, u = R q mit sechs Freiheitsgraden \[A: das angeschraubte Teil gibt nicht nach\]. Es ist eine genaue Bindung, keine Straffeder: Gelöst wird mit festgehaltener Gruppe, dazu kommen sechs Formen ψ\_j, in denen die Gruppe eine Starrkörperbewegung macht und das übrige Bauteil im Gleichgewicht folgt; u = K\_fest⁻¹ f + ψ (ψ^T K ψ)⁻¹ ψ^T f. Starre Gruppen mit gemeinsamen Knoten werden eine. Knoten, die ein Lager hält, gehören nicht zur Gruppe; hält es den größeren Teil einer Gruppe nur in einem Teil der Richtungen, bricht die Rechnung mit Meldung ab. Das Feld gilt **nur für die Resonanzfrequenzen**; Optimierung, Festigkeit, Verformung und Lagerkräfte bleiben gleich, ein fertiger Lauf bleibt gültig. Ohne das Feld wiegt die Punktmasse nur; hält das echte Teil seine Flächen zusammen, liegen die echten Frequenzen höher. **Statt der Anzahl eine Grenze (Nutzer, 22.12.2026):** Mit `resonanz_bis_Hz` kommen alle Frequenzen bis dahin, höchstens 20; beides zusammen ist ein Fehler. Gerechnet wird eine Frequenz mehr, sie belegt, dass darunter keine fehlt. Liegt keine unter der Grenze, steht die niedrigste mit diesem Hinweis im Bericht. **Mit Frequenzbereichen (Nutzer, 31.12.2026)** wird immer bis zum höchsten Ende gerechnet, auch wenn sonst keine Resonanzfrequenzen verlangt sind, und wenigstens drei Schwingungen stehen da. Ein Bereich ist frei, wenn keine Frequenz darin liegt (Enden eingeschlossen); fehlt der Nachweis oder liegen mehr als 20 Frequenzen darunter, ist der Schritt nicht ausführbar. Eine Frequenz unter dem Bereich ist kein Mangel, der Bericht nennt sie: Beim Hochdrehen läuft ein Motor durch sie hindurch. „So leicht wie möglich“ rechnet mit (Bereichsende / Frequenz)² als Ausnutzung.

**Knicken (Nutzer, 22.12.2026; `validation/knicken.py`).** Nur auf Wunsch (`knicken`, Voreinstellung aus) und nur mit dem Nachweis: je Lastfall der kleinste positive **Knickfaktor** λ aus (K + λ K\_σ) φ = 0 am selben Tetraedernetz. K\_σ ist die Spannungssteifigkeit ∫ σ\_ij (∂\_i u\_k)(∂\_j v\_k) dV mit den Spannungen des Lastfalls; λ gilt für alle Lasten des Lastfalls zusammen, auch Schwer- und Fliehkraft. Negative λ gehören zur umgekehrten Last und werden nicht gezeigt (dafür gibt es den Gegenlastfall). Lager und Federn wie im Nachweis; ein Bolzenlager bleibt so anliegend, wie es der Lastfall ergeben hat \[A\]; ein Flächendruck behält seine Richtung \[A\]. Verfahren: Block-Lanczos im Skalarprodukt von K mit dem Mehrgitter des Nachweises. Interne Programmkonstanten: `LOESERTOLERANZ` = 1e-6, `FORMTOLERANZ` = 1e-3, `FAKTOR_OFFEN` = 100 (darüber steht „über 100“, ohne Knickform). **Urteil:** unter 1 beanstandet; von 1 bis 3 ein Hinweis, kein Mangel (3 ist eine Vorsichtsgrenze \[A\], weil gedruckte Teile nicht ganz gerade sind; kein Datenblattwert); darüber unauffällig. Grenzen: gerades Bauteil, kurze Belastung bei Raumtemperatur, starre Lager, kein Verhalten nach dem Knicken; `verbindet_starr` einer Punktmasse wirkt hier nicht. Der Faktor streut mit dem Netz, am Motorhalter um 3 %.

**Woher die Werte einer Prüfung kommen (Nutzer, 22.12.2026).** Gebaut wird, was mit Werten aus dem Datenblatt auskommt (Verformung, Lagerkräfte, Resonanzfrequenzen, Knicken). Braucht eine Prüfung mehr (Ermüdung, Kriechen, Ausschlag bei Resonanz, meist auch Festigkeit bei Wärme), sagt das Programm, dass die Werte aus eigenen Versuchen kommen müssen, und rechnet ohne sie nicht. Geschätzte Werte setzt es dafür nicht ein. Die vorhandene, gekennzeichnete Schätzung fehlender elastischer Kennwerte im Materialprofil bleibt davon unberührt.

Bei Grenzwertüberschreitung im Nachweis meldet das Programm Auslastung und Abweichung zum Voxel-FE; das Ziel ändert es nicht. Lochleibung und Randabstand der gedruckten Bohrungen sind nicht Teil des Nachweises.

## Bericht und Ausgabedateien

Pro Lauf entsteht ein Ordner mit Zeitstempel:

- `ergebnis.stl`: das druckbare Netz
- `bericht.html`: der Bericht (Inhalt unten)
- `kurzbericht.html`: die Kurzfassung des Berichts (unten); das Fenster zeigt sie nach einem Lauf zuerst
- `konfiguration.yaml`: Kopie der Eingaben mit Hash
- `dichtefeld.npz`: das Dichtefeld, damit sich ein Lauf fortsetzen oder neu auswerten lässt
- `verlauf.jsonl`: Nachgiebigkeit, Volumen, G\_k je Lastfall, Grauanteil und Änderung je Iteration
- `checkpoint.npz`: Zwischenstand, mit dem `fortsetze` einen abgebrochenen Lauf weiterführt
- `status.json`: das Urteil des Laufs (Bedeutung in `urteil.py`)
- `kennzahlen.json`: Masse vorher und nachher, Auslastung, größte Verformung, Startinseln, für Reiter Ergebnis und Läufeliste (`report/kennzahlen.py`)
- `name.txt`: der Name, den der Nutzer dem Lauf gegeben hat (nur nach dem Umbenennen)
- `spannungsbild.npz` und `spannung_netz.npz`: von Mises in MPa am Original und am optimierten Teil (Voxelmodell) und die Spannung am Tetraedernetz des Nachweises, für die Ansichten „Spannung Original“ und „Spannung optimiert“
- `verformung.npz`: die Verschiebung je Lastfall am Tetraedernetz des Nachweises, für die Ansicht „Verformung“
- `resonanz.npz` (nur auf Wunsch): Frequenz, Massenanteile und Form je Schwingung am selben Netz, für die Ansicht „Resonanzfrequenzen“

Der Bericht enthält:

- **Eingaben:** alle Nutzereingaben, das Materialprofil mit Sicherheitsfaktor, Datenqualität und Probenprofil, die internen Konstanten.
- **Massen:** Entwurfsraum gefüllt, Zielmasse, erreichte Masse des fertigen Netzes, geschützte Masse, Gesamtmasse und die Abweichung zwischen Voxelmodell und CAD.
- **Steifigkeit:** Nachgiebigkeit vorher und nachher je Lastfall.
- **Festigkeit:** Auslastung als Bereich (niedriger, mittlerer, hoher Materialwert), Ort der höchsten Auslastung, Zahl der Neuberechnungen mit geringerer Reduktion und die vorgeschlagene Reduktion.
- **Fertigung:** erreichter kleinster Durchmesser in XY, Brückenflächen mit Länge und Verankerung aus der Prüfung am Netz, Überhänge über dem Filterwinkel.
- **Nachweis:** Abweichung des CalculiX-Ergebnisses vom eigenen Voxel-FE.
- **Verformung und Lagerkräfte:** größte Verformung je Lastfall, Schiefstellung je belasteter Bohrung, Kraft und Moment je Lagerstelle; im Kurzbericht nur die jeweils größten Werte.
- **Resonanzfrequenzen** (nur auf Wunsch): Frequenz und Massenanteil je Schwingung, schwingende Masse; im Kurzbericht nur die niedrigste.
- **Warnungen** und Meldungen des Laufs.

**Entschieden wird am fertigen Netz** (Nutzer, 02.12.2026): Die Festigkeit des Bauteils beurteilt der Nachweis am fertigen Netz, denn das wird gedruckt; die Prüfung am binarisierten Voxelmodell ist ein Zwischenwert und steht im Bericht als „Voxelmodell“. Ohne Nachweis am Netz entscheidet das Voxelmodell, und das wird gesagt.

**Kurzfassung** (Nutzer, 02.12.2026; `report/kurzbericht.py`): Nach einem Lauf zeigt das Fenster zuerst eine Seite mit dem Wesentlichen; ein Knopf und ein Verweis schalten auf den vollständigen Bericht, der bei jedem Lauf gespeichert bleibt. Inhalt: **Ergebnis** (Urteil, jede beanstandete oder nicht ausführbare Prüfung mit Grund, Hinweis auf angesetzte Kennwerte und auf einen fehlenden Netznachweis), **Festigkeit** (höchste Auslastung am fertigen Netz, Grenze 1,0, Sicherheitsfaktor), **Masse** (vorher → fertiges Netz mit geschützten Zonen, Ersparnis in g und %), **Steifigkeit** (Nachgiebigkeit des binarisierten Voxelmodells gegenüber dem vollen Entwurfsraum in %, beide am Voxelmodell), **Druckbarkeit** (Druckausrichtung, Startinseln am fertigen Netz, Überhänge und Brücken, zu dünne Stellen als Anzahl und Fläche, schwebende geschützte Zonen), **Berechnungsgrundlage** (Werkstoff mit Sicherheitsfaktor, Lasten, Lager), **Lauf** (Bauteil, Datum, Dauer, Kennung). Ein Bild gibt es nicht (Nutzer). Die Kurzfassung rechnet nichts neu; scheitert sie, bleibt der volle Bericht. Tabellen tragen Spaltenbreiten und Abstände als Attribute, weil das Berichtsfenster CSS dafür nicht auswertet.

## Meilensteine

Neun Meilensteine (M0 bis M8); M0 bis M7 bauen die Engine, M8 die Oberfläche; jeder mit einem messbaren Abnahmekriterium; er gilt erst als erledigt, wenn sein Test läuft. Toleranzen sind Vorschläge und werden im jeweiligen Test festgelegt.

1. **M0 Grundlagen und Spike-Tests.** Konfigurationsformat mit Versionsnummer, Einheiten mm-t-s-N-MPa. *Spike A:* Löser auf deiner Hardware messen (Jacobi-CG, PARDISO, AMG mit Nullraum) bei rund 16.000, 57.000 und 150.000 Elementen mit Hohlräumen, dazu Speicherbedarf. *Spike C:* CalculiX-Würfel mit `ENGINEERING CONSTANTS` gegen die E(α)-Formel, dazu der isotrope Sonderfall. *Spike D:* Dichtefeld zu Isofläche (Marching Cubes und manifold3d), Glättung, Bohrung per Boolean wieder einsetzen. Spike E: Framework-Prüfung mit pyMOTO: 3D-Beispiel laufen lassen, feste und leere Zonen setzen, Zeit auf deinem Rechner messen (die orthotrope Elementmatrix ist vorab geprüft); bei Misserfolg torch-fem oder eigener Kern. *Abnahme:* alle vier Spikes (A, C, D, E) dokumentiert, Framework, Löser und Gittergröße entschieden.
2. **M1 Isotroper 3D-Kern.** Eigenes Hexaeder-FE, geschützte (feste) und leere Zonen außerhalb der Optimierung, mehrere Lastfälle, Lasteinleitung an markierten Flächen. Aufbau auf dem in Spike E gewählten Gerüst; PyTopo3D dient als Vergleichsrechnung. *Abnahme:* Kragbalken stimmt mit der Handrechnung, Patchtest, Starrkörper- und Gleichgewichtsprüfung, Gradiententest gegen Differenzenquotient, Vergleich mit CalculiX auf demselben Modell.
3. **M2 Filter, Projektion, Mindestgröße, Zielmasse.** Dichtefilter, Heaviside-Projektion mit Fortsetzung, MMA (pyMOTO) unter der Volumenbedingung, OC als Vergleich. Die internen Konstanten für Iterationsgrenze und β-Fortsetzung werden hier festgelegt (die Abbruchtoleranz entfiel am 29.10.2026 mit dem Konvergenzabbruch). *Abnahme:* Mindestgröße am binarisierten Ergebnis gemessen, Verhältnis von Filterradius zu Voxelkante ermittelt (die Faustregel „dreifach“ wird geprüft), Zielmasse getroffen; MBB-Balken gegen den Literaturwert; MMA und OC erreichen dort vergleichbare Nachgiebigkeit.
4. **M3 Geometrie-Ausgabe und Nachweis.** Isofläche, Glättung, Bohrungen einsetzen, STL, Tetraedernetz (ursprünglich Gmsh, seit 01.11.2026 fTetWild, siehe „Vernetzer“), CalculiX. *Abnahme:* Netz wasserdicht, Steifigkeit des geglätteten Netzes gegenüber dem Voxelmodell berichtet, Auswertevorschrift für Spitzenspannungen festgelegt.
5. **M4 Orthotrope Steifigkeit.** Material aus dem Profil des Nutzers, Konstitutivmatrix je Element konstant. *Abnahme:* isotroper Würfel reproduziert, E(α) gegen die CalculiX-Gegenprobe, Sensitivitäten gegen Differenzenquotient geprüft.
6. **M5 Überhang- und Brückenfilter.** Zuerst die Formulierung lesen (Langelaar 2016, 2017). *Abnahme:* Testkörper zeigt im Slicer keine Überhänge über dem Filterwinkel; Kosten in Masse und Steifigkeit berichtet; Brücken bis zur Brückenlänge bleiben erhalten, längere verschwinden; mit Brückenlänge 0 stimmt der Filter mit pyMOTO überein; die Prüfung am Netz wie im Slicer meldet zu lange und einseitig gestützte Flächen richtig.
7. **M6 Festigkeit.** Spannungen und Versagensindex, Festigkeitsbedingung in der Optimierung (Spannungsrelaxierung, geglättete Moden, P-Norm mit adaptiver Normierung, adjungierte Lösung, MMA), Prüfung am binarisierten Ergebnis, Empfehlung einer geringeren Reduktion bei Überschreitung. *Abnahme:* Gradiententest der Festigkeitsbedingung gegen den Differenzenquotienten; Index stimmt mit der CalculiX-Nachrechnung überein; an drei Testteilen hält das Ergebnis die Grenze, oder das Programm meldet die Überschreitung mit Empfehlung.
8. **M**7 Druckausrichtung aus Nutzerflächen (Abschnitt „Zusatzfunktion“), Teil der Engine.
9. **M8 Oberfläche.** GUI, Prüfansicht, Profile, Berichtsexport.

## Zusatzfunktion: Druckausrichtung aus Nutzerflächen (M7, Teil der Engine)

Die Kurzrechnung gehört zur Engine und wird nach der Festigkeit (M6) gebaut, weil sie den Versagensindex braucht. Sie rechnet kurz aus, in welcher der vom Nutzer genannten Ausrichtungen das Teil für die anliegenden Lasten am besten druckbar ist; die Topologieoptimierung läuft nur einmal, in der gewählten Ausrichtung. Es gibt keine Optimierung je Richtung.

1. **Richtungen nennen.** Der Nutzer trägt zuerst Kräfte und Lager ein und nennt mindestens zwei mögliche Druckrichtungen (ebene Bettflächen). Das Programm wählt nie eine Richtung, die der Nutzer nicht genannt hat; bei nur einer Richtung läuft keine Kurzrechnung.
2. **Kurzrechnung je Fläche.** Die Druckrichtung z ist die nach innen zeigende Flächennormale. Je Ausrichtung wird das Modell neu voxelisiert (grob) und einmal linear gerechnet, am vollen Bauraum mit den orthotropen Materialwerten. Lässt sich eine Lage mit den Eingaben nicht aufbauen (etwa eine Symmetrieebene senkrecht zur Druckrichtung bei aktivem Überhangfilter, 12.11.2026), wird sie mit dem Grund übersprungen und in den Warnungen genannt; bleibt weniger als zwei, bricht die Kurzrechnung mit dem ersten Grund ab, statt still eine Lage zu wählen. Bewertet wird der Versagensindex der Zwischenschicht (Normal- und Schubanteil): Anteil des belasteten Volumens über einem Schwellwert und ein aggregierter Wert statt des Maximums, weil das Maximum an Lasteinleitungen vom Netz abhängt \[A\].
3. **Zusatzkriterien** ohne Gewichte, der Reihe nach: Liegen Kandidaten beim Zwischenschicht-Index innerhalb von 10 % des besten, entscheidet der Stützbedarf (Anteil der nach unten zeigenden Oberfläche des Entwurfsraums, deren Neigung gegen die Senkrechte größer ist als der Überhangwinkel), danach die Größe der Bettfläche. Das Band von 10 % ist eine Annahme, M7 stimmt es ab. Aggregiert wird mit dem P-Mittel (p = 8), also (Mittelwert von f^p)^(1/p), über alle Elemente außerhalb der Lasteinleitungszonen, damit verschiedene Elementzahlen je Ausrichtung vergleichbar bleiben \[A\]. Gegenüberliegende Seiten sind sonst kaum unterscheidbar.
4. **Vorschlag.** Mit Zahlen (Kennwert je Ausrichtung, Abstand zur zweiten Wahl, Überhang-Aufschlag). Bei knapper Entscheidung sagt das Programm das. Der Nutzer bestätigt oder legt die Ausrichtung selbst fest.

**Offen.** Der Versagensindex am vollen Bauraum ist nicht der Index am optimierten Bauteil. Die Rangfolge kann sich nach der Optimierung ändern. Abnahmekriterium für M7: Bei drei bis fünf Testteilen stimmt die vorhergesagte beste Ausrichtung mit dem Ergebnis eines vollen Optimierungslaufs je Ausrichtung überein, oder die Abweichung wird dokumentiert. Schräge Flächen sind kein Sonderfall, weil das Modell je Ausrichtung ins Druckkoordinatensystem gedreht wird.

## Oberfläche (zuletzt, M8)

Die GUI schreibt und liest nur die Konfigurationsdatei. Vorbild für die Eingabe ist der Dialog „Generate Study“ in Solid Edge: ein schmaler Dialog mit einem Schieber für die Rechenqualität samt ungefährer Rechenzeit, einem Schieber für die Massenreduktion von 5 % bis 95 %, den Feldern Ausgangsmasse und Zielmasse und den Knöpfen Generieren, Schließen und Hilfe. Das Prinzip wird übernommen:

- **Voxelgröße** als Schieber (kleiner heißt genauer), darunter die geschätzte Rechenzeit aus dem Kalibrierlauf des Planers.
- **Gewichtsreduktion** als Schieber von 5 % bis 95 % oder als Eingabe in Gramm oder Kilogramm. Ausgangsmasse (Entwurfsraum) und Zielmasse stehen daneben und ändern sich sofort mit; eine Eingabe der Zielmasse stellt den Prozentwert um.
- Die übrigen Eingaben stehen im selben Fenster in aufklappbaren Bereichen: Drucker (Schichthöhe, Überhangwinkel, Brückenlänge mit Startwert 10 mm wie in OrcaSlicer, kleinster Durchmesser in XY), Material und Optimierung (Voxelgröße, Gewichtsreduktion). Material und Druckerprofil sind Auswahlmenüs (Dropdown) mit gespeicherten Profilen, deren Werte sich überschreiben lassen (beim Material auch der Sicherheitsfaktor); eingeklappt zeigt jeder Bereich seine wichtigsten Werte. Die Druckrichtungen werden im 3D-Fenster markiert.
- **Modellansicht:** 3D-Fenster, in dem Kräfte, Lager, geschützte Bereiche und Bettflächen durch Anklicken markiert werden.
- **Lagerung in Worten** (Nutzer, 27.12.2026; `ui/lagerung.py`): Ein Lager bekommt eine Vorwahl mit erklärendem Satz: „Fest verschraubt“ (x, y, z), „Drehbar auf Bolzen“ (radial, axial; nur Bohrungen), „Gleitet auf der Fläche“ (nur die Achse quer zur Fläche; nur ebene, achsparallele Flächen) oder „Eigene Richtungen“ mit ausgeschriebenen Haken. Gespeichert werden wie bisher nur die gesperrten Richtungen.
- **Startseite** (Nutzer, 27.12.2026; `ui/start.py`): Solange kein Bauteil geöffnet ist, stehen statt leerer Felder „Bauteil öffnen“, „Projekt öffnen“, die zuletzt benutzten Dateien und die fünf Schritte Bauteil, Lager, Last, Material, Rechnen. Knöpfe und Reiter, die ein Bauteil brauchen, sind gesperrt.
- **Befehlsleiste** (Nutzer, 27.12.2026; `ui/qt/leiste.py`): Jede Lagerart und jede Lastart hat einen eigenen Knopf. Symmetrie (Mitte, Senkrecht, Durch Linie, Drehsymmetrie) ist ein Knopf mit Menü; dabei öffnet sich neben dem Bild ein Fenster mit je einem Auswahlfeld für jede nötige Stelle, das wartende Feld ist hervorgehoben, jede Auswahl lässt sich einzeln ersetzen (Nutzer, 31.12.2026; `ui/qt/symmetriefenster.py`). Die Drehachse geben eine Bohrung, eine runde Außenfläche, ein Kegel oder eine runde Kante, den 0°-Punkt eine Ecke oder die Mitte einer Kante, Bohrung oder Fläche (Nutzer, 01.01.2027; `ui/bezug.py`); eine nahe Ecke gilt vor der Kante, eine Kante vor der Fläche. Beim Darüberfahren leuchtet nur, was das wartende Feld annimmt. Der Knopf steht mit Beste Lage und Messen in der Gruppe „Werkzeuge“; Anleitung, Discord und Spenden stehen unter „Hilfe“. Die Leiste passt bei 1280 Bildpunkten Fensterbreite ohne Bildlauf (gemessen unter Windows bei 100 %).
- **Linke Seite** (Nutzer, 27.12.2026; `ui/qt/schieber.py`): Gewichtsreduktion, Voxelgröße und Rundung haben neben dem Schieber ein Zahlenfeld zum Eintippen. Hinzufügen, Ändern, Speichern und Löschen von Material, Maschine und Einstellung stehen in einem kleinen Menü neben der Auswahl. „Übernehmen“ ist nur umrandet, solange Änderungen nicht angewendet sind; am auffälligsten bleibt „Optimierung starten“.
- **Flächen auswählen** (Nutzer, 31.12.2026; `ui/qt/flaechenwahl.py`): Lager, Lasten und geschützte Bereiche haben oben im Fenster ein Auswahlfeld mit der Liste ihrer Flächen, wie in CAD-Programmen. Ein Klick im Bild fügt eine Fläche hinzu, ein zweiter oder das ✕ nimmt sie weg; Strg ist nicht nötig. Eine Torsion hat genau eine Bohrung, ein weiterer Klick ersetzt sie. Beim Bearbeiten wartet das Feld erst nach einem Druck darauf, damit ein versehentlicher Klick nichts ändert. Ändern sich dort die Flächen, entstehen die Schutzbereiche mit dem eingestellten Offset neu. Passt eine Fläche nicht, steht der Grund im Fenster, und die bisherige Auswahl bleibt. **Drehachse der Fliehkraft** (Nutzer, 01.01.2027): dasselbe Feld, neben dem Bild. Die Achse geben dieselben runden Stellen wie bei der Drehsymmetrie; sie steht als Linie im Bild, solange das Fenster offen ist. Die Zahlen lassen sich weiter eintippen, und ohne gewählte Achse gibt es kein OK. In der Lastentabelle ohne Bild bleibt die Liste der markierten Bohrungen. **Bettfläche** (Nutzer, 01.01.2027; `ui/qt/bettfenster.py`): dasselbe Feld, neben dem Bild; jeder Klick ersetzt die Auswahl, und die Fläche ist vor OK im Bild zu sehen. Genommen werden nur ebene Flächen, unter die das Bauteil nicht hinausragt (bis zu einer halben Voxelkante); sonst steht der Grund im Fenster. Gibt es schon eine Bauteillage, wird sie geändert; eine weitere entsteht nur über „Neue Bauteillage“. **Messen** (Nutzer, 01.01.2027; `ui/qt/messfenster.py`): zwei Felder A und B neben dem Bild, darunter die Maße in Worten und der Abstand; im Bild stehen nur A und B. Der erste Klick ist A, jeder weitere wählt B neu, ein Klick neben das Bauteil hebt beide auf. Wählbar sind Flächen, Kanten und Ecken. Gemessen wird immer der kürzeste Abstand, nicht der zwischen den angeklickten Stellen (`ui/abstand.py`); dort stehen dann auch A und B. Parallele Flächen geben ihren Abstand senkrecht dazu, Rundes zusätzlich den Abstand der Mitte oder Achse.
- **Projektübersicht** (Nutzer, 27.12.2026; `ui/uebersichtsnamen.py`): Vom Programm vergebene Namen stehen in Worten und mit ihrem Wert da („Kraft 4 · 250 N“ statt „kraft4“, „Lager 1 · Fest verschraubt“), eigene Namen bleiben. Davor steht ein Punkt in der Farbe vom Bauteil. Schutzbereiche stehen unter dem Lager oder der Last, zu der sie gehören; die Gruppe „Geschützte Bereiche“ zeigt nur die übrigen. Gespeichert wird weiter der ursprüngliche Name. Ein Klick auf einen Eintrag öffnet dasselbe Fenster wie beim Festlegen, mit allen Werten; ein eigenes Eigenschaftsfeld gibt es nicht mehr. Der Offset gilt dort für alle Schutzbereiche der Definition; sind sie verschieden, ändert man sie einzeln (Nutzer, 27.12.2026). Die Farben der Definitionen bleiben unverändert (Entscheidung des Nutzers, 27.12.2026).
- **Prüfansicht** vor dem Start (nur lesen) mit den abgeleiteten Größen, internen Konstanten und Warnungen; sie wird mit dem Ergebnis gespeichert.
- **Ergebnis:** 3D-Ansicht, Kennzahlen vorher und nachher (Masse, Steifigkeit, Auslastungsbereich), Warnungen, STL-Export. Der Reiter beginnt mit dem Urteil samt Grund und den Werten Masse, Auslastung, Verformung und Startinseln; die Warnungen zur nächsten Rechnung stehen dort nicht. Alle Läufe stehen in der Projektübersicht, der neueste oben; ein Klick zeigt den Lauf, ein eigener Name ist möglich (Nutzer, 27.12.2026).
- **Ansicht „Verformung“:** das Ergebnis je Lastfall verformt gezeichnet und nach |u| in mm gefärbt, das unverformte Teil blass dahinter. Überhöhung automatisch (größte Verformung = 5 % der Bauteildiagonale \[A\]), echte Größe oder eigener Wert; sie steht an der Skala, die immer die berechneten mm zeigt.
- **Ansicht „Resonanzfrequenzen“:** Liste der Schwingungen (Hz, Massenanteil je Achse) neben dem 3D-Bild; das Bauteil schwingt in der Form der gewählten Zeile, mit Anhalten und einstellbarem Ausschlag (Voreinstellung 5 % der Bauteildiagonale \[A\]). Farbe nur im Vergleich zum stärksten Punkt, keine Millimeter: Den wirklichen Ausschlag kennt die Rechnung nicht. Unter der Liste steht ein Diagramm (Nutzer, 31.12.2026; `strength/resonanzbild.py`, `verstaerkung`): Kraft an den Lagern beim Rütteln über der Frequenz, bezogen auf ein starres Bauteil, je Richtung x, y, z aus Frequenzen und Massenanteilen; ein Klick wählt die nächste Schwingung. Gerechnet ist die Lage der Spitzen. Ihre Höhe folgt aus einer angenommenen Dämpfung von 2 % \[A\]; die senkrechte Achse hat deshalb keine Zahlen. Frequenzbereiche des Laufs, die frei bleiben sollen, sind farbig hinterlegt.
- **Einheiten (Einstellung):** In den allgemeinen Einstellungen wählt der Nutzer je Größe die Einheit der Zahlenfelder: Länge mm oder in, Kraft N oder lbf, Spannung MPa oder psi, Masse g, kg oder lb (Voreinstellung mm, N, MPa, g). Die Einstellung wirkt nur auf Anzeige und Eingabe der Oberfläche, gilt global (Qt-Ablage, nicht Projektdatei) und berührt weder Konfigurationsdatei, Bericht noch Konsole; intern bleibt alles mm, t, s, N, MPa. Die Einheit der Markerdatei (`bauraum.einheit`) bleibt eine Eigenschaft des Projekts.

Technik: PySide6 und pyvistaqt für die eingebettete 3D-Ansicht \[A\].

## Version 2 und 3 (nach M8, nicht Teil der ersten Fassung)

Diese Punkte werden erst gebaut, wenn das Programm fertig ist. Die Hinweise im Bericht dazu entfallen in Version 1, weil das Programm sie nicht berechnet.

- **Kriechen:** braucht ein zeitabhängiges Materialmodell (Kriechmodul über der Zeit) und Messwerte dazu. Beides liegt in Version 1 nicht vor.
- **Mehrere Lastfälle an einer Bohrung** sind schon in Version 1 möglich (siehe „Markieren“). In Version 2 kommt die Optimierung des schlechtesten Lastfalls statt der gewichteten Summe der Nachgiebigkeiten dazu. Für die Festigkeit gilt jeder Lastfall schon in Version 1 einzeln.

* **Druckpfad (Version 2 bis 3):** Bahnen, Wände, Füllung und Muster im Material- und Festigkeitsmodell, dazu die passenden Eingaben (Düse, Linienbreite, Wandanzahl, Füllung). Der Einfluss ist groß: Eine Studie fand bei gleicher Geometrie bis zu 426 % Unterschied in der Versagenslast zwischen Infill-Mustern \[L\]. Version 1 rechnet deshalb mit Materialwerten, die mit den späteren Druckeinstellungen gemessen sind.

## Umsetzung in VS Code: Einrichtung und Arbeitsweise

Dieses Dokument ist als Auftrag an einen KI-Code-Assistenten in VS Code gedacht. Du arbeitest Meilenstein für Meilenstein; der Assistent schreibt Tests und Code, die Tests entscheiden, ob ein Meilenstein fertig ist. Der Code selbst gehört nicht in dieses Dokument.

**Einrichtung (einmalig):**

1. Miniforge (conda-forge) installieren, VS Code mit der Python-Erweiterung und dem Assistenten deiner Wahl.
2. Ordner `voxwerk` anlegen, darin `git init`.
3. Umgebung mit fester Python-Version, in der Miniforge Prompt: `conda create -n so -c conda-forge python=3.11`, dann `conda activate so` (3.11 ist ein Vorschlag \[A\]; ob alle Pakete dazu passen, prüft M0). Pakete aus conda-forge: `numpy scipy scikit-image trimesh shapely pytest calculix gmsh pythonocc-core`; per pip: `pymoto`, optional `pypardiso` (braucht die MKL-Bibliothek, unter Windows ungeprüft). *(Historisch: `gmsh` und `pythonocc-core` gehören seit dem 01.11.2026 nicht mehr dazu; STEP liest `cadquery-ocp-novtk` aus PyPI. Der verbindliche Aufbau steht in environment.yml.)*
4. Den Block aus dem Abschnitt „Projektanweisungen“ als Datei im Projektstamm anlegen. VS Code erkennt `.github/copilot-instructions.md` automatisch und unterstützt auch `AGENTS.md` (experimentell) und `CLAUDE.md` (für Claude Code und andere Claude-Werkzeuge) \[L\]. Eine Datei genügt; der Inhalt ist derselbe.
5. Dieses Konzept als `docs/konzept.md` ablegen (Export des Dokuments als Markdown), damit der Assistent es lesen kann.

**Arbeitsweise je Meilenstein:**

1. Den Arbeitsauftrag des Meilensteins (Abschnitt „Arbeitsaufträge“) in den Assistenten kopieren.
2. Der Assistent schreibt zuerst die Tests, dann den Code. Er fragt nach, wenn etwas im Konzept fehlt oder widersprüchlich ist.
3. `python -m pytest` muss grün sein, das Abnahmekriterium wird geprüft, dann `git commit`.
4. Nach jedem Meilenstein trägst du Messwerte und Abweichungen in dieses Dokument ein (Abschnitt „Grenzen und offene Punkte“).

**Was du selbst beiträgst:** Beispielläufe ausführen, Fehlermeldungen an den Assistenten weitergeben, Hardware-Messungen (Spike A), Materialwerte für die Profile selbst bestimmen, Slicer-Kontrollen und eigene Testteile nach Bedarf.

## Projektanweisungen für den Code-Assistenten

Diesen Block unverändert in die Anweisungsdatei kopieren (siehe oben):

```markdown
# Voxwerk: Projektanweisungen

## Ziel
3D-Topologieoptimierung (SIMP) für FDM-Bauteile mit anisotropem Material. Python-Programm,
keine CAD-Erweiterung. Verbindliche Quelle ist docs/konzept.md. Formeln, Konventionen und
Meilensteine dort nicht eigenmächtig ändern; Abweichungen zuerst mit Begründung vorschlagen.

## Konventionen (verbindlich)
- Druckkoordinatensystem: z = Druckrichtung. Modell, Lasten und Lager werden einmal gedreht,
  zurückgedreht wird erst beim Export.
- Einheiten intern mm, t, s, N, MPa (Dichte in t/mm^3). Umrechnung nur an Ein- und Ausgabe.
- Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy), Schub als Ingenieurs-Scherung.
- Nummerierung von Knoten und Elementen: x am schnellsten, dann y, dann z. Lokale Hexaeder-
  Knoten in derselben Reihenfolge (identisch zu pyMOTO). Freiheitsgrad = 3*Knoten + Richtung.
- nu13: Kontraktion in z bei Zug in x, also S[2,0] = -nu13/E1.
- Zonen: aktiv = Entwurfsvariable. fest (geschützt) = bleibt im FE-Modell mit Dichte 1, ist
  keine Variable, zählt nicht zum Volumen und nicht zum Filter. leer = Dichte 0, keine Variable.

## Code-Regeln
- Python 3.11, Typannotationen, NumPy vektorisiert. Keine Schleifen über Elemente in der
  Optimierungsschleife.
- Reine Funktionen, kein globaler Zustand, Zufall nur mit festem Seed.
- Nichtnullmuster und Indexlisten einmal aufbauen, je Iteration nur den Wertevektor neu bilden.
- float64. Keine stillen Standardwerte: fehlende oder widersprüchliche Eingaben ergeben eine
  klare deutsche Fehlermeldung und Abbruch. Interne Programmkonstanten stehen im Konzept und im Bericht.
- Sprache der Anzeige (Entscheidung des Nutzers, 27.11.2026): Alles, was das Programm zeigt --
  Oberfläche, Meldungen und Warnungen der Rechnung, Bericht --, erscheint in der eingestellten
  Sprache (Deutsch oder Englisch). Im Quelltext bleiben die Meldungen deutsch; übersetzt wird an
  der Anzeigegrenze (`ui/sprache.py`), Sätze mit Werten über Vorlagen mit Lücken.
- Jede Stufe der Entwurfskette hat forward und backward und einen Gradiententest.
- Neue Abhängigkeiten nur nach Rückfrage.
- Zielsystem ist Windows (PowerShell). Pfade mit pathlib, keine festen Trennzeichen. Programme (ccx, gmsh) per subprocess mit Argumentliste aufrufen, nicht als Befehlstext. Befehle für PowerShell angeben.

## Tests
- Zuerst Tests, dann Code. `python -m pytest` muss grün sein, bevor ein Meilenstein als
  fertig gilt. Pflichttests stehen im Konzept (Abschnitt Tests und Arbeitsaufträge).

## Vorgehen
- Ein Meilenstein pro Auftrag, kleine Commits, nach jedem Schritt das Testergebnis berichten.
- Bei Unklarheit fragen, nicht raten. Aussagen mit [A] im Konzept sind Annahmen; sie werden
  durch Tests oder Messungen geprüft, nicht vorausgesetzt.

## Befehle
- Installation: pip install -e ".[export,test]" (Anführungszeichen für PowerShell)
- Tests: python -m pytest

## Ordner
src/voxwerk/{config,core,geometry_in,material,fem,design,optimize,manufacturing,strength,
postprocess,validation,report,ui}, tests/, examples/, docs/
```

## Schnittstellen (nur Signaturen)

Diese Signaturen legen fest, was die Module einander anbieten. Die Rümpfe schreibt der Assistent; Namen dürfen sich mit Begründung ändern, die Aufgaben nicht.

```python
# core/problem.py
@dataclass(frozen=True)
class Problem:
    grid: GridSpec                  # nelx, nely, nelz, h in mm
    material: MaterialModel
    zones: Zones                    # bool-Masken (nel,): active, solid (geschützt), void
    supports: np.ndarray            # gesperrte Freiheitsgrade
    load_cases: list[LoadCase]      # Kraftvektor (ndof,) + Gewicht
    printer: PrinterSpec            # Schichthöhe, Überhangwinkel, Brückenlänge, Mindestdurchmesser XY
    objective: Objective            # Gewichtsreduktion in Prozent oder Masse

# material/model.py
class MaterialModel(Protocol):
    def stiffness(self) -> np.ndarray: ...                           # C, 6x6
    def failure_index(self, stress: np.ndarray) -> np.ndarray: ...   # je Element, Prüfung
    def failure_modes(self, stress: np.ndarray, eps: float) -> tuple[np.ndarray, np.ndarray]: ...  # geglättete Moden g (nel, 5) und dg/dσ (nel, 5, 6) für die Festigkeitsbedingung

# fem/operator.py
class FEOperator(Protocol):
    def assemble(self, scale: np.ndarray) -> spmatrix: ...
    def factorize(self, K: spmatrix) -> Solver: ...                  # Solver.solve(rhs)
    def element_energy(self, u: np.ndarray) -> np.ndarray: ...       # u_e^T KE0 u_e

# design/stages.py
class DesignStage(Protocol):
    def forward(self, x: np.ndarray) -> np.ndarray: ...
    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray: ...   # Rückwärtsableitung

# optimize/functionals.py
class Functional(Protocol):
    def value(self, state: State) -> float: ...
    def gradient(self, state: State) -> np.ndarray: ...

# optimize/optimizers.py
class Optimizer(Protocol):
    def update(self, x, f0, df0, g, dg) -> np.ndarray: ...         # g, dg: Bedingungen

# fem/solvers.py
class LinearSolver(Protocol):
    def factorize(self, K: spmatrix) -> Solver: ...                # direkt, CG, Multigrid

# postprocess/mesh.py
def density_to_mesh(grid: np.ndarray, h: float, threshold: float, smooth_iterations: int) -> Mesh: ...
def threshold_for_mesh_volume(grid, h, target_volume, smooth_iterations) -> float: ...
```

**Regeln für alle Schnittstellen:** Arrays haben die Form (nel,) oder (ndof,); Rückgaben sind neue Arrays, keine Veränderung der Eingabe; Fehler werden als `ValueError` mit deutscher Meldung geworfen. `backward` liefert die Ableitung an dem Punkt, an dem `forward` ausgewertet wurde, und wird gegen Differenzenquotienten getestet.

## Konfigurationsdatei (Entwurf)

Eine YAML-Datei beschreibt einen Lauf vollständig. Die GUI schreibt und liest sie später nur.

```yaml
version: 1
# Alle Koordinaten und Richtungen im CAD-Koordinatensystem; das Programm dreht sie mit.
# Mittelpunkt eines Zylinders = Mitte seiner Länge; Normale der Bettfläche zeigt ins Bauteil.
bauraum:
  datei: bauteil.step             # Entwurfsraum; im CAD Ausgespartes bleibt leer
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45        # maximal, von der Senkrechten
  bruecken_laenge_mm: 10          # maximal
  bruecke_aktiv: true             # false = keine Brücken in der Netzprüfung (Länge 0)
  support_aktiv: true             # false = Überhangfilter entfällt (Stützen vorhanden)
  min_durchmesser_xy_mm: 3.0      # kleinster Durchmesser senkrecht zur Druckrichtung
                                  # ODER statt dessen (nie beides): wandzahl: 2 und
                                  # wandbreite_mm: 0.45, d = 2 * Wandzahl * Wandbreite;
                                  # es gilt der größere Wert von d und 3 * Voxelkante
  druckrichtungen:                # eine oder mehrere Bettflächen als Kandidaten
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
    - name: hochkant
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 1, 0]}
  richtung_wahl: kurzsimulation   # oder ein Name aus der Liste, zum Beispiel flach
material: pla_basic               # Profil aus materials/
voxelgroesse_mm: 2.0              # zugleich die Rechengenauigkeit
ziel:
  gewichtsreduktion: {prozent: 60}   # oder {gramm: 50} oder {kilogramm: 0.05}
  # verformung_mm: 0.2               # optional: so weit dürfen sich belastete Flächen verschieben
lager:
  - name: schraubenloch_links
    auswahl:
      zylinder: {mittelpunkt_mm: [10, 20, 5], achse: [0, 1, 0], radius_mm: 2.6, laenge_mm: 10}
symmetrie:                       # optional: Entwurf spiegelsymmetrisch
  - name: mitte
    ebene: {punkt_mm: [50, 20, 0], normale: [1, 0, 0]}
# drehsymmetrie:                 # optional statt symmetrie: Entwurf wiederholt sich um eine Achse
#   achse_punkt_mm: [0, 0, 0]
#   achse_richtung: [0, 0, 1]
#   nullpunkt_mm: [32, 0, 0]     # hier beginnt die Teilung (0°)
#   anzahl: 5
#   gespiegelt: false            # true: jeder Abschnitt in sich gespiegelt
federn:                          # optional: elastisch gehaltene Fläche
  - name: gummilager
    auswahl:
      ebene: {punkt_mm: [90, 20, 5], normale: [1, 0, 0]}
    steifigkeit_N_mm: [0, 20, 0]   # Gesamtwert je Richtung x, y, z (CAD); null = keine Feder
kraefte:
  - name: last_rechts
    lastfall: 1
    auswahl:
      zylinder: {mittelpunkt_mm: [90, 20, 5], achse: [0, 1, 0], radius_mm: 2.6, laenge_mm: 10}
    kraft_N: [0, 0, -120]
    moment_Nmm: [0, 0, 0]          # um den Schwerpunkt der Auswahl
    # verschiebung_mm: 0.3           # optional: so weit darf sich diese Fläche höchstens verschieben
    # verschiebung_richtung: alle    # alle | kraft | x | y | z (CAD)
    # verdrehung_grad: 0.5           # optional: so weit darf sie sich höchstens verdrehen
geschuetzt:
  - name: wandung_links
    auswahl:
      hohlzylinder: {mittelpunkt_mm: [10, 20, 5], achse: [0, 1, 0], innen_radius_mm: 2.6, aussen_radius_mm: 5.6, laenge_mm: 10}
  - name: wandung_rechts
    auswahl:
      hohlzylinder: {mittelpunkt_mm: [90, 20, 5], achse: [0, 1, 0], innen_radius_mm: 2.6, aussen_radius_mm: 5.6, laenge_mm: 10}
# frequenzbereiche:               # optional: hier soll das Bauteil nicht mitschwingen
#   - {name: motor, von_Hz: 0, bis_Hz: 120}
experte: {}                       # optional: glaettungsschritte, stuetzgewicht (nur diese werden gelesen; jeder andere Schlüssel gibt eine Warnung)
```

**Prüfregeln beim Einlesen** (jede Verletzung ergibt eine Meldung mit Feldnamen, keinen Standardwert):

- `version` bekannt; unbekannte Felder werden gemeldet.
- Mindestens ein Lager und eine Kraft; Lastfälle sind fortlaufend nummeriert; jede Auswahl trifft Material (Entwurfsraum oder geschützten Bereich).
- Alle Maße positiv; Überhangwinkel zwischen 0 und 90 Grad, bei 90 ist der Filter aus (Stützen nötig); der Winkel wird auf einen Bruch p/q nach unten gerundet, der wirksame Winkel (axial und diagonal) steht in Prüfansicht und Bericht (Abschnitt „Überhangfilter“); Brückenlänge 0 heißt keine Brücken; jede Bettfläche hat eine Normale ungleich Null (wird normiert), berührt den Entwurfsraum, und der ganze Entwurfsraum liegt auf der Seite der Normale (Toleranz eine halbe Voxelkante); die Kurzsimulation braucht mindestens zwei Kandidaten, und \`richtung\_wahl\` ist \`kurzsimulation\` oder ein vorhandener Name.
- Voxelgröße größer als ein Drittel des Mindestdurchmessers: Warnung (Faustregel ungeprüft \[A\], M2 misst). Größer als ein Viertel: Hinweis auf knappe Auflösung (siehe "Haken Mindestdicke").
- Genau eine Angabe bei der Gewichtsreduktion (Prozent, Gramm oder Kilogramm); Prozent zwischen 5 und 95 (wie im Solid-Edge-Dialog) \[A\]; eine absolute Reduktion muss ebenfalls 5 bis 95 % der Masse des Entwurfsraums entsprechen. Nicht erreichbare Ziele werden gemeldet.
- Geschützte Bereiche und Lager überlappen den Entwurfsraum; Auswahlen im CAD-Ausgesparten werden gemeldet.
- Material existiert; Konstitutivmatrix positiv definit (sonst Meldung mit den beteiligten Kennwerten); Sicherheitsfaktor im Profil mindestens 1.

### Materialprofil (Entwurf)

Jedes Material ist eine eigene Datei. Die allgemeinen Profile (PLA, ABS, PETG, ASA und weitere) legt der Nutzer selbst an; mitgeliefert wird nur das Beispielprofil. Der Sicherheitsfaktor wird hier eingestellt. Die Zahlen sind Beispielwerte, keine Messwerte.

```yaml
name: PLA Basic
steifigkeit:
  E1_MPa: 3500          # in der Schichtebene (E1 = E2)
  E3_MPa: 3300          # quer zu den Schichten
  nu12: 0.36
  nu13: 0.36            # Kontraktion in z bei Zug in x
  G13_MPa: 1250
festigkeit:
  Xt_MPa: 50            # Zug in der Schichtebene
  Xc_MPa: 55            # Druck in der Schichtebene
  Zt_MPa: 25            # Zug quer zu den Schichten
  Zc_MPa: 40            # Druck quer zu den Schichten
  S_MPa: 20             # Zwischenschichtschub
streuung:               # ± Anteil für niedrigen und hohen Wert [A]
  Zt: 0.2
  S: 0.2
  G13: 0.3
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0  # zulässig ist Festigkeit geteilt durch diesen Wert
datenqualitaet: 1       # 1 Datenblatt oder Beispiel, 2 teilweise gemessen, 3 gemessen
probenprofil: ""         # Text: wie die Proben gedruckt wurden; erscheint im Bericht
```

## Arbeitsaufträge je Meilenstein

Jeder Auftrag wird einzeln in den Assistenten kopiert, zusammen mit den Abschnitten „Numerische Methode“ und „Code-Architektur“. Vorlage am Anfang jedes Auftrags: „Lies docs/konzept.md. Setze Meilenstein Mx um. Schreibe zuerst die Tests. Frage nach, wenn etwas fehlt.“ Fertig ist ein Meilenstein, wenn alle Tests grün sind, das Abnahmekriterium gemessen ist und die Messwerte im Dokument stehen.

### M0 Spikes

- **Spike A, Löser** (`spikes/loeser_messung.py`): Quader mit zentralem Balken aus 30 % Material, Rest mit E\_min = 1e-9 · E0, Festeinspannung an einer Seite, Last an der Stirnseite. Löser: SciPy-LU, CG mit Jacobi-Vorkonditionierer, PARDISO (nur mit MKL), AMG mit Starrkörpermoden als Nahnullraum. Größen etwa 16.000, 57.000 und 150.000 Elemente. Ausgabe: Tabelle mit Zeit je Lösung, Iterationen und Spitzenspeicher.
- **Spike C, CalculiX:** Würfel mit `*ELASTIC, TYPE=ENGINEERING CONSTANTS` (Reihenfolge E1, E2, E3, ν12, ν13, ν23, G12, G13 / G23; Transversalisotropie: ν23 = ν13, G23 = G13) und `*ORIENTATION`. Zug in x, in z und um 45° gedreht. Vergleich mit der Formel für E(α); isotroper Sonderfall als Gegenprobe. Zuerst Name und Ort der CalculiX-Programmdatei in der conda-Umgebung ermitteln und den Aufruf aus Python testen (Windows). *Abnahme:* Abweichung höchstens 1 % (Vorschlag).
- **Spike D, Netz:** Dichtefeld aus einem Beispiel, Isofläche per Marching Cubes, Taubin-Glättung, Bohrung als Zylinder per Boolean (manifold3d oder OpenCASCADE) wieder einsetzen. *Abnahme:* Netz wasserdicht, Bohrungsdurchmesser stimmt.
- **Spike E, Rest:** pyMOTO-Beispiel laufen lassen, feste und leere Zonen setzen, Zeit messen.

### M1 Isotroper 3D-Kern

- **Dateien:** `config/` (YAML lesen, Prüfregeln aus dem Abschnitt Konfiguration), `material/`, `fem/`, `core/problem.py`, geometry\_in/ (STL zuerst über trimesh, STEP sobald M0 die Installation geklärt hat; Drehen ins Druckkoordinatensystem; Voxelisieren; Auswahlobjekte).
- **Vorgaben:** H8 mit 2×2×2 Gauß-Punkten; Elementsteifigkeit proportional zu h; Muster einmal aufbauen; `assemble(scale)`, `factorize`, `element_energy`; Lager als gesperrte Freiheitsgrade der Auswahl; Lastvektor als statisch äquivalente Knotenkräfte.
- **Tests:** Symmetrie und Rang 18 der Elementmatrix; Starrkörperbewegung ohne Energie; Skalierung mit h; Patchtest bei konstanter Dehnung; Reaktionsgleichgewicht; Kragbalken nähert sich bei Verfeinerung der Timoshenko-Lösung; E(α) gegen Formel; ν-Konvention; pyMOTO-Gegenprobe (übersprungen, wenn pyMOTO fehlt); Voxelvolumen von Quader und Zylinder gegen die exakten Werte und Konvergenz mit der Voxelgröße; Auswahlobjekte treffen die erwarteten Knoten; Knotenkräfte aus Kraft und Moment haben dieselbe Resultierende und dasselbe Moment; die Drehung bringt die Normale der Bettfläche auf +z.
- **Abnahme:** wie im Meilenstein; Kragbalken-Verhältnis steigt mit der Verfeinerung auf nahe 1.

### M2 Filter, Projektion, Optimierer

- **Dateien:** `design/` (Filter, Projektion), `optimize/` (Funktionale, MMA aus pyMOTO, OC als Vergleich).
- **Ablauf einer Iteration (verbindlich):**
  1. ρ̃ = W x (nur aktive Elemente), ρ̄ = Projektion(ρ̃).
  2. Volle Dichte: aktiv = ρ̄, fest = 1, leer = 0.
  3. s = E\_min + ρ^p (1 − E\_min); K = Σ s\_e KE0 (nur Werte neu).
  4. Je Lastfall: u = K⁻¹ f, c\_k = fᵀu, ce\_k = u\_eᵀ KE0 u\_e.
  5. c = Σ w\_k c\_k; ∂c/∂ρ\_e = −p ρ^(p−1) (1 − E\_min) Σ w\_k ce\_k.
  6. Rückwärts: ∂c/∂ρ der aktiven Elemente, mal dρ̄/dρ̃, dann Wᵀ.
  7. Volumen V = Mittelwert von ρ̄ (aktiv), ∂V/∂x = Wᵀ (dρ̄/dρ̃ / n\_aktiv). Ab M5 wird das Volumen auf der Ausgabe des Überhangfilters gebildet und seine Ableitung durch den Filter zurückgeführt.
  8. MMA aus pyMOTO (Normierung und Bewegungsgrenze nach Abschnitt „Optimierer“); OC-Update mit Bisektion auf V (Bewegungsgrenze 0,2, Dämpfung 0,5) als Vergleich; Fortsetzung von β; feste Iterationsgrenze; Protokoll; Checkpoint.
- **Tests:** Filter erhält konstantes Feld; Zeilensumme eins; Adjungierten-Test; Radius unter Voxelkante ergibt Identität; Projektion in den Grenzfällen mit Ableitung; Gesamtgradient gegen Differenzenquotient mit festen und leeren Zonen und orthotrop; MMA und OC treffen das Volumen; Nachgiebigkeit sinkt; geschützte Elemente sind keine Variablen und zählen nicht zum Volumen.
- **Abnahme:** wie im Meilenstein; dazu Verhältnis von Filterradius zu gemessener Mindestgröße.

### M3 Netz, Nachweis

- **Dateien:** `postprocess/`, `validation/` (Vernetzer, ursprünglich Gmsh, seit 01.11.2026 fTetWild; CalculiX-Eingabe und Ergebnis lesen) sowie report/ (Bericht und Ausgabedateien).
- **Vorgaben:** Schwelle per Bisektion auf das geglättete Netzvolumen (Marching Cubes interpoliert zwischen Elementmitten, deshalb nicht auf die Voxelzahl); Polster um das Feld; Flächen nach außen; Taubin; Bohrungen aus dem CAD wieder einsetzen; Tetraedernetz mit fTetWild (ursprünglich Gmsh); Material über `ENGINEERING CONSTANTS`. *(Gmsh dort historisch: seit dem 01.11.2026 vernetzt fTetWild, STEP liest OCP.)*
- **Tests:** Netz wasserdicht, Volumen innerhalb von 0,3 % des Ziels; Kragbalken in CalculiX gegen das eigene FE; Auswertevorschrift für Spitzenspannungen.

### M4 Orthotrope Steifigkeit

- **Vorgaben:** Materialprofil lesen, C aus dem Profil, sonst unverändert (die Konstitutivmatrix ist je Element konstant, weil das Modell ins Druckkoordinatensystem gedreht ist).
- **Tests:** isotroper Würfel reproduziert das isotrope Ergebnis; Gesamtgradient orthotrop; Vergleich mit CalculiX. Erwartung: Die Form ändert sich nur wenig, weil die Steifigkeitsanisotropie klein ist \[R\].

### M5 Überhang- und Brückenfilter

- **Vorgaben:** Langelaar (2016, 2017) zuerst lesen. Stufe zwischen Projektion und Setzen der festen und leeren Elemente; feste Elemente gehen als gedruckt und stützend (ξ = 1), leere als nicht stützend (ξ = 0) in die Stützung ein; Schicht für Schicht entlang z; glattes Maximum der Stützelemente, glattes Minimum mit der gewünschten Dichte; Bett gilt als gestützt; Sensitivität rückwärts durch die Schichten; Parameter: Überhangwinkel, Exponent, ξ₀, ε. Eigene Implementierung, pyMOTO nur als Referenz (der Brückenterm von M5 ist seit 30.11.2026 entfernt); dazu die Prüfung am Netz wie im Slicer (Abschnitt „Überhangfilter“).
- **Tests:** (Brückenterm seit 30.11.2026 entfernt, seine Tests mit ihm) Gradiententest; Monotonie (mehr ρ ergibt nie weniger ξ); Material auf einer geschützten Zone gilt als gestützt; Brücke kürzer als L bleibt, längere und unterbrochene Brücken verschwinden; Prüfung am Netz: Brücke von 8 mm bei L = 10 mm zulässig, 12 mm gemeldet, einseitig gestützte Platte als Überhang gemeldet; Testkörper im Slicer ohne Überhänge über dem Filterwinkel; Vergleich mit dem Überhangfilter von pyMOTO bei gleichen Parametern; Winkel 30°, 45° und 60° am Testkörper (wirksamer Winkel richtig gerundet und angezeigt); in pyMOTO direction = (0, 0, 1) setzen.

* **Dateien:** `manufacturing/` (Überhang- und Brückenfilter als Stufe der Entwurfskette, Prüfschritt für Spannen).

### M6 Festigkeit

- **Vorgaben:** Spannung am Elementmittelpunkt im Druckkoordinatensystem; Versagensindex nach dem Abschnitt „Mathematische Festlegungen“; Bewertung am binarisierten Ergebnis; Materialbereich mit niedrigem, mittlerem und hohem Wert; Festigkeitsbedingung in der Schleife nach dem Abschnitt „Festigkeit“ (σ = ρ^q C0 B u, geglättete Moden, P-Norm mit adaptiver Normierung je Lastfall, adjungierte Lösung mit derselben Faktorisierung, MMA). Prüfung am Ergebnis nach demselben Abschnitt (geglättetes Maximum außerhalb der Lasteinleitungszonen, mittlerer Materialwert). Empfohlene Reduktion aus einem Schritt V\_neu = V · (1 + 0,5 · (r − 1)), r = Index geteilt durch die Grenze, abgerundet auf ganze Prozent; verlangt die Formel mehr als den Entwurfsraum, die Mitte zwischen V und dem vollen Raum. Neu gerechnet wird nur auf Wunsch des Nutzers, mit Warmstart ab dem Lauf. Das Ergebnis ist ein Vorschlag an den Nutzer, das Ziel wird nicht still geändert. Heuristik ohne Konvergenzgarantie \[A\].
- **Tests:** Gradiententest der Festigkeitsbedingung mit der ganzen Dichtekette (Filter, Projektion, Überhang und Brücken); Kragbalken: Bedingung im Ergebnis eingehalten; Index bei einachsigem Zug in mehreren Winkeln gegen die Handrechnung; die Empfehlung folgt der Formel und liegt unter der bestellten Reduktion; hält der volle Entwurfsraum nicht, gibt es keine; „Weiter“ rechnet ab dem Optimiererstand des Laufs und lehnt jede andere Änderung als die Reduktion ab; der Index in geschützten Zonen und Lasteinleitungszonen löst keine Empfehlung aus; das Ziel des Nutzers wird nicht überschrieben.

* **Dateien:** `strength/` (Spannungen, Versagensindex, Festigkeitsbedingung, Prüfung, Vorschlag), Anbindung der Bedingung in `optimize/`.

### M7 und M8

**M7 Druckausrichtung**

- **Dateien:** `manufacturing/orientation.py`.
- **Vorgaben:** Abschnitt „Zusatzfunktion“. Je Kandidat drehen, mit doppelter Voxelgröße voxelisieren \[A\], je Lastfall eine lineare Lösung am vollen Bauraum mit orthotropem Material; Zwischenschicht-Index aus σzz⁺/Z\_t und Schub/S; P-Mittel (p = 8) und Anteil über 0,5 außerhalb der Lasteinleitungszonen \[A\]; Rangfolge der Reihe nach ohne Gewichte; Ausgabe als Tabelle mit Abstand zur zweiten Wahl.
- **Tests:** nur Kandidaten des Nutzers werden bewertet; bei einer Richtung keine Rechnung; ein spiegelsymmetrisches Bauteil mit gespiegelten Kandidaten ergibt gleiche Werte; Zugstab: Last in der Schichtebene schlägt Last quer zu den Schichten.
- **Abnahme:** nach dem Abschnitt „Zusatzfunktion“ (drei bis fünf Testteile).

**M8 Oberfläche:** Abschnitt „Oberfläche“.

## Typische Fehler (für Assistent und Prüfung)

Diese Punkte sind aus der Planung bekannt und führen zu stillen, falschen Ergebnissen. Jeder hat einen Test oder eine Kontrolle.

- **Reihenfolge der lokalen Knoten oder der Freiheitsgrade vertauscht:** die Steifigkeitsmatrix bleibt symmetrisch, aber falsch. Kontrolle: Starrkörper-, Patch- und Gegenprobe-Test.
- **Ingenieurs- und Tensor-Scherung verwechselt:** Faktor 2 in den Schubtermen, besonders in `E(α)` und im Spannungsvektor. Kontrolle: `E(α)` gegen die Formel.
- **ν13-Konvention:** die Nachgiebigkeitsmatrix wird unsymmetrisch oder falsch. Kontrolle: positiv definit und symmetrisch.
- **Einheiten gemischt** (g, mm, N): Dichte in t/mm³, Spannungen in MPa. Umrechnung nur an Ein- und Ausgabe.
- **Filter nicht normiert oder passive Elemente im Filter:** Randeffekt, falsche Dichten. Kontrolle: konstantes Feld bleibt konstant.
- **Volumen auf x statt auf der projizierten Dichte gerechnet:** Optimierer trifft die Zielmasse nicht. Kontrolle: Volumentest des Optimierers.
- **Vorzeichen der Sensitivität:** ∂c/∂ρ ist negativ (mehr Material macht steifer). Kontrolle: Gradiententest.
- **Feste Elemente zählen zum Volumen oder zur Zielmasse:** gilt nur für den Entwurfsraum. Kontrolle: Test „geschützte Elemente sind keine Variablen“.
- **Matrix jede Iteration neu aufgebaut statt nur die Werte:** Laufzeit steigt stark.
- **Schleifen über Elemente in der Optimierung:** vektorisieren.
- **Marching Cubes auf die Voxelzahl abgestimmt:** das Netz wird zu klein, weil zwischen Elementmitten interpoliert wird. Schwelle auf das Netzvolumen abstimmen.
- **Netz ohne Polster am Rand:** die Fläche ist nicht geschlossen.
- **Negatives Netzvolumen:** Flächen zeigen nach innen; Orientierung prüfen.
- **Starre Kopplung am Bolzenloch:** versteift das Loch künstlich. Verteilte Knotenkräfte verwenden.
- **H8 mit nur ein bis zwei Elementen über der Rippendicke:** Biegesteifigkeit zu hoch (Schublocking); Mindestgröße einhalten.
- **Sprünge bei der Fortsetzung von p und β:** Optimierer verklemmt; schrittweise erhöhen.
- **Zufall ohne Seed, globale Zustände:** Läufe nicht reproduzierbar.

* **STEP-Einheit nicht gelesen** (Zoll statt mm): Das Bauteil ist falsch skaliert. Kontrolle: Abmessungen im Bericht gegen das CAD.
* **Normale der Bettfläche zeigt nach außen statt ins Bauteil:** Das Bauteil steht auf dem Kopf. Kontrolle: Test der Drehung.
* **Randvoxel falsch gezählt:** Voxelvolumen und CAD-Volumen weichen stark ab. Kontrolle: Test mit Quader und Zylinder.

- **Pfade mit Leerzeichen oder Umlauten** beim Aufruf von CalculiX und dem Vernetzer (ursprünglich Gmsh): Der Aufruf scheitert oder liest eine falsche Datei. Kontrolle: Aufruf mit Argumentliste, Test mit einem Ordner mit Leerzeichen im Namen.


- **Geschützte Zonen im Überhangfilter vergessen:** Material auf ihnen gilt als ungestützt und verschwindet. Kontrolle: Test mit Material auf einer geschützten Zone.

* **Spannung mit ρ^p statt ρ^q oder in leeren Elementen ausgewertet:** Scheinspannungen in leeren Bereichen, der Optimierer bleibt hängen. Kontrolle: Test mit einem leeren Element in einem belasteten Balken.

## Grenzen und offene Punkte

Die größte Unsicherheit ist der Rechenaufwand auf dem Voxelgitter, danach die Materialwerte und die Festigkeitsbedingung. Die Laufzeit auf dem Voxelgitter ist nicht geklärt; M0 misst sie auf deiner Hardware.

Entwurfsentscheidungen dazu: Der Löser ist austauschbar (Abschnitt „Code-Architektur“), optimiert wird auf grobem Gitter, und ein Planer schätzt vor jedem Lauf Speicher und Zeit. Die Lösungszeit wächst mit der Elementzahl und verschlechtert sich durch Hohlräume (E\_min); Feinheit kommt aus Glättung und den exakten CAD-Teilen.

- **Treppenränder und Glättung:** Das Voxelmodell und das geglättete Netz haben verschiedene Steifigkeiten; M3 berichtet die Abweichung. Spitzenspannungen an Treppenstufen sind numerisch.
- **Mindestgröße:** Die Faustregel „dreifache Elementkante“ ist ungeprüft \[A\]. M2 misst sie. Die Empfehlung 4 Voxel stützt sich auf je einen Lauf an zwei Bauteilen \[A\]. Am zweiten (`winkel_test`, d = 3 mm, 3 bis 5 Voxel je d, 150 Iterationen, 22.11.2026) war die Netznachgiebigkeit der fertigen Teile bei allen drei Feinheiten gleich (5,33 / 5,11 / 5,31 N·mm), die Rechenzeit stieg etwa mit der Elementzahl; ein Lastfall, entworfene Formen unterscheiden sich zwischen den Läufen.
- **Organische Formen und FDM:** Wie dünn eine Rippe gedruckt werden kann, legt der Nutzer mit dem kleinsten Durchmesser fest, nicht die Rechnung.
- **Überhangfilter:** Die Originalarbeit von Langelaar ist nicht im Volltext gelesen (Aufbau aus der pyMOTO-Dokumentation und aus Wu und Xiao 2022); Wechselwirkung mit dem Mindestdurchmesser ist ungetestet.
- **Festigkeitsbedingung:** Das Maximalspannungs-Kriterium ignoriert Wechselwirkungen; der Vorschlag einer geringeren Reduktion ist eine Heuristik ohne Konvergenzgarantie. Die Festigkeitsbedingung in der Schleife ist Teil der Engine; sie gilt als numerisch schwierig, und die globale Aggregation kontrolliert lokale Spannungen nur näherungsweise \[L\], deshalb folgt die Prüfung am Ergebnis. Sie verdoppelt etwa die Zahl der Gleichungslösungen je Iteration (eine adjungierte Lösung je Lastfall) \[A\].
- **Bohrungen:** Lochleibung und Randabstand gedruckter Bohrungen sind nicht im Modell; die Last wird als verteilte Knotenkräfte aufgebracht, reale Spitzen zeigt nur der Nachweis.
- **Material:** G13, Z-Festigkeit und Schubfestigkeit müssen gemessen werden; Literaturwerte streuen stark \[L\]. Kriechen, Temperatur und Eigenspannungen sind nicht im Modell.
- **Werkzeuge:** Was Altair, NX und Fusion 360 intern tun, ist nicht geprüft. Alle Aussagen zu pyMOTO, torch-fem, FEniTop und PyTopo3D stammen aus Projektbeschreibungen, nicht aus eigenen Läufen; die Eignung klärt Spike E.
- **Installation:** Unter Windows gibt es CalculiX, Gmsh und pythonocc-core auf conda-forge \[L\]; PyPardiso, manifold3d und der Aufruf von CalculiX sind ungeprüft; Test in M0.

* **Geschützte Zonen:** Sie sind im FE-Modell steif, aber nicht Teil von Zielmasse, Filter und Optimierung. Die Lastübertragung hängt an ihrer Dicke im Voxelgitter (eine Wandung von ein bis zwei Elementen). Die Alternative, Lasten direkt an der Grenzfläche des Entwurfsraums ohne feste Elemente anzusetzen, würde Kräfte auf leere Elemente wirken lassen und ist deshalb nicht vorgesehen \[A\]. Ob die Dicke reicht, zeigt M1 im Vergleich mit CalculiX.

- **Brückenlänge:** Gilt nur noch für die Prüfung am Netz (wie OrcaSlicer, \[Q\]); die Optimierung kennt seit 30.11.2026 keine Brücken.
- **Mindestdurchmesser:** anisotroper Filter; R\_z ist eine interne Konstante \[A\]. Der Wert gilt für Material, nicht für Hohlräume.
- **Homogenes Material:** Bahnen, Wände und Füllung sind in Version 1 nicht abgebildet. Die Festigkeitswerte gelten für die Druckeinstellungen, mit denen die Materialwerte gemessen wurden; das Materialprofil hat dafür ein Textfeld, das der Bericht anzeigt.

## Quellen

Nur aus Suchergebnissen und Kurzfassungen, nicht im Volltext geöffnet (Stand 01.10.2026):

- [PyTopo3D: 3D-SIMP in Python mit STL-Ein- und -Ausgabe](https://arxiv.org/abs/2504.05604v1)
- FEniTop (FEniCSx, Struct. Multidisc. Optim. 67, 2024), nur aus einer Literaturliste bekannt: doi:10.1007/s00158-024-03818-7
- [Mirzendehdel et al.: festigkeitsbasierte Topologieoptimierung mit Tsai-Wu für FDM](https://ersl.wisc.edu/publications/2018/AnisotropicStress.pdf)
- [Trivers: Tsai-Wu in dichtebasierter Optimierung (Masterarbeit)](https://qspace.library.queensu.ca/items/4a28f61d-0cf6-4083-8577-e24378aced22)
- [Anisotrope Festigkeit mit Hoffman-Kriterium in SIMP](https://academic.oup.com/jcde/article/10/2/892/7110403)
- [Zweistufige anisotrope festigkeitsbasierte Optimierung (NSF)](https://par.nsf.gov/servlets/purl/10492196)
- [MIT: Anisotropie von FDM-Teilen, Topologieoptimierung](https://dspace.mit.edu/bitstream/1721.1/116338/1/Additive%20manufacturing.pdf)
- [Yao et al.: getrennte Versagensmoden bei FDM-PLA](https://pure.nwpu.edu.cn/en/publications/tensile-failure-strength-and-separation-angle-of-fdm-3d-printing-/)
- [UTS: räumliche Orthotropie gedruckter PLA-Proben](https://opus.lib.uts.edu.au/bitstream/10453/186075/2/1-s2.0-S026382312400243X-main.pdf)
- [Politecnico di Torino: gedrucktes PLA, Zug gegen Druck](https://iris.polito.it/handle/11583/2840444)
- [AON3D: Z-Festigkeit, Zug- gegen Scherprobe](https://canadamakes.ca/case-studies/leading-the-development-of-am-standards-with-z-direction-strength-characterization-aon3d-2022-06-02)
- [Weibull-Analyse Zwischenschichtfestigkeit (Beispiel PETG-Datenblatt)](https://espace2.etsmtl.ca/32374/1/83%20-%20Weibull%20analysis%20of%20the%20effect%20of%20d.pdf)
- [CalculiX-Forum: ENGINEERING CONSTANTS und Zeilenreihenfolge](https://calculix.discourse.group/t/silent-termination-in-orthotropic-material-analysis/3883)
- [CalculiX 2.23 (Freigabedaten)](https://prepomax.discourse.group/t/calculix-2-23-has-released/3626)
- [manifold3d-Bibliothek](https://github.com/elalish/manifold)
- [pythonocc-core-wheels (inoffizielle pip-Pakete, Hinweis zu conda-forge)](https://pypi.org/project/pythonocc-core-wheels/)
- [CadQuery: Installation mit OCP](https://cadquery.readthedocs.io/en/latest/installation.html)
- [mmapy: MMA-Optimierer für Python](https://pypi.org/project/mmapy/)

* [pyMOTO: Überhangfilter nach Langelaar (Beschreibung und Parameter)](https://pymoto.readthedocs.io/en/stable/stubs/pymoto.OverhangFilter.html)
* [Langelaar 2017: Additive-Manufacturing-Filter für druckfertige Entwürfe](https://link.springer.com/doi/10.1007/s00158-016-1522-2)
* [Fernández et al. 2020: Mindest- und Höchstgröße, Mindestabstand](https://arxiv.org/abs/2003.00263v1)
* [Kumar, Fernández: Längenmaß, Überhang und Baurichtung](https://ar5iv.labs.arxiv.org/html/2204.07333)

- [pyMOTO: modulares Framework (PyPI)](https://pypi.org/project/pyMOTO)
- [pyMOTO-Dokumentation](https://pymoto.readthedocs.io/en/stable/)
- [torch-fem: GPU-fähiges, differenzierbares FEM](https://pypi.org/project/torch-fem)
- [FEniTop: FEniCSx-Topologieoptimierung mit STL-Export](https://link.springer.com/article/10.1007/s00158-024-03818-7)
- [PyTopo3D (PyPI)](https://pypi.org/project/pytopo3d/0.2.0/)
- [xeltofab: Dichtefeld zu druckfertigem Netz](https://pypi.org/project/xeltofab/)
- [Netzaufbereitung mit Marching Cubes, Taubin und pymeshfix](https://spectralbrain.readthedocs.io/en/latest/api/_autosummary/spectralbrain.io.meshing.html)
- [Taubin- gegen Laplace-Glättung (Beschreibung)](https://www.pypi.org/project/phenotastic/)

* [VS Code: Anweisungsdateien für den Assistenten (copilot-instructions.md, AGENTS.md, CLAUDE.md)](https://code.visualstudio.com/docs/copilot/customization/custom-instructions)
* [Scikit-Topt: Python-Bibliothek für Topologieoptimierung auf Tetraedernetzen (JOSS 2025)](https://joss.theoj.org/papers/10.21105/joss.09092.pdf)

- [Zhang, Cheng, Wang 2022: Überhangwinkel mit Überhanglängen-Relaxierung](https://link.springer.com/article/10.1007/s11431-021-1996-y)
- [conda-forge: CalculiX 2.23 für Windows, Linux und macOS](https://anaconda.org/conda-forge/calculix)

* [conda-forge: Gmsh 4.15 für Windows, Linux und macOS](https://anaconda.org/conda-forge/gmsh)
* [conda-forge: pythonocc-core 7.9 für Windows, Linux und macOS](https://anaconda.org/conda-forge/pythonocc-core)

- [pyMOTO: OverhangFilter (Parameter und Richtung)](https://pymoto.readthedocs.io/en/latest/stubs/pymoto.OverhangFilter.html)
- [Vergleich schichtweiser und kontinuierlicher Überhangfilter (Winkel an das Gitter gebunden)](https://link.springer.com/article/10.1007/s00158-021-02887-2)

* [PrusaSlicer, Quellcode (Brückenerkennung in BridgeDetector, LayerRegion, PrintObject)](https://github.com/prusa3d/PrusaSlicer)
* [OrcaSlicer, Quellcode (Max bridge length, remove\_bridges\_from\_contacts in PrintObject)](https://github.com/SoftFever/OrcaSlicer)

- [Wu, Xiao 2022: schichtweiser Filter mit Überhangwinkel und Überhanglänge (offen zugänglich, 2D; im Volltext gelesen)](https://academic.oup.com/jcde/article/9/2/364/6537182)

* Le, Norato, Bruns, Ha, Tortorelli 2010: Stress-based topology optimization for continua (Struct. Multidisc. Optim.), Spannungsrelaxierung und adaptive P-Norm; nicht im Volltext geöffnet

- [Compton et al.: Infill-Muster bei topologieoptimierten FDM-Teilen](https://par.nsf.gov/biblio/10291825)
- [Überhangfilter mit Strafterm](https://link.springer.com/10.1007/s00158-019-02194-x)
