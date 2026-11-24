# Rechenaufwand: Was andere Programme anders machen (Recherche, 24.11.2026)

**Anlass.** M8-Test am Wandwinkel (Voxelkante 1,5 mm, 80 % Gewichtsreduktion, 150 Iterationen):
Der Lauf dauerte rund 30 Minuten, belastete den PC stark, und das Ergebnis war unbrauchbar (Netz aus
drei losen Teilen, Last an keinem Lager). Der Nutzer will **nicht** Werte herunterdrehen, damit es
läuft: Seine Wünsche (Reduktion, Mindestdicke, feine Voxelkante) sollen gelten, und das Programm
soll damit umgehen. Frage: Wie machen es andere Programme?

**Stand.** Vorschlag und Befund, **keine Änderung** am Konzept oder am Code. Die Quellen sind nur
auf Zusammenfassungsebene gelesen (Suchtreffer, Kurzfassungen); Zahlen aus Veröffentlichungen sind
nicht nachgerechnet. Annahmen sind mit [A] markiert.

## 1. Gemessen an unserem Lauf (Wandwinkel, 24.11.2026)

Zeiten aus den Dateizeiten des Laufordners und aus `verlauf.jsonl`:

| Abschnitt | Dauer | Anteil |
|---|---|---|
| Optimierung, 150 Iterationen (je 3,6 s, erste 9,4 s) | 10,2 min | 34 % |
| Export und Spannungsbild | 0,6 min | 2 % |
| **Nachweis am Tetraedernetz** (fTetWild, quadratische Tetraeder, CG mit AMG) | **19,3 min** | **64 %** |

Rund zwei Drittel der Zeit gehen also in den **unabhängigen Nachweis**, nicht in die Optimierung.
Das Fenster hat dafür den Knopf „Vorschau“ (Optimierung ohne Nachweis). Frühere Messungen (arbeitsstand,
S9): Der Nachweis braucht 34 bis 37 kB Speicher je Tetraeder und bei 193.000 Tetraedern 571 s mit 271
CG-Iterationen; die Optimierung braucht etwa 8 bis 11 kB je Voxelelement (angesammelte Matrizen).

Die Elementzahl des Wandwinkels: 438.976 Elemente im Quader, davon 179.038 aktiv (41 %). Der Speicher
folgt den **Quaderelementen**, nicht den aktiven [A].

## 2. Was die Recherche zeigt

- **Altair Inspire/OptiStruct (kommerziell):** Die Mindestdicke ist standardmäßig das **Dreifache der
  Elementgröße**, genau wie bei uns (`VOXELTEILER` = 3). Kleinere Mindestdicke heißt längere Laufzeit
  und mehr Speicher; bei zu wenig Speicher kommt die Meldung „Mindestdicke erhöhen“. Auch dort
  lagert OptiStruct bei zu wenig Arbeitsspeicher auf die Festplatte aus. Das ist dieselbe Grenze wie
  unsere. ([Inspire: Dickenvorgaben](https://help.altair.com/inspire/en_us/topics/inspire/structure/optimization_thickness_constraints.htm),
  [Speicherfehler im Forum](https://community.altair.com/discussion/22800/error-insufficient-memory-to-run-optimization-increase-the-minimum-thickness-in-the-run-optimization-window),
  [OptiStruct: Fertigung](https://help.altair.com/hwsolvers/os/topics/solvers/os/mfg_topology_opt_intro_c.htm))
- **Fusion Generative Design:** Die Rechnung läuft in der **Cloud** (AWS), nicht auf dem eigenen PC.
  ([Autodesk](https://www.autodesk.com/products/fusion-360/blog/topology-optimization-and-autodesk-fusion/),
  [AWS-Fallstudie](https://aws.amazon.com/solutions/case-studies/autodesk-fusion-delivers-generative-design-case-study))
  Dass es „bei denen schnell geht“, liegt also zum Teil an fremder Hardware.
- **Forschungscodes mit sehr hoher Auflösung:** Matrixfreie, geometrische Mehrgitterlöser, oft auf
  der Grafikkarte. Wu, Dick und Westermann rechnen 621 x 488 x 1000 Voxel
  ([TUM, 2015/2016](https://www.cs.cit.tum.de/cg/research/publications/2015/high-resolution-topology-optimization)).
  **TOP3D_XL** (Wang, Aage, Wu, Sigmund, Westermann, 2025) schafft bis zu **128 Millionen
  Hexaederelemente auf einem PC mit 64 GB**, also höchstens rund 0,5 kB je Element
  ([TUM](https://www.cs.cit.tum.de/cg/research/publications/2025/efficient-large-scale-3d-topology-optimization-with-matrix-free-matlab-code/),
  [DTU](https://www.topopt.mek.dtu.dk/apps-and-software/scalable-3d-matrix-free-matlab-code)).
  **Unser Wert liegt bei 8 bis 11 kB je Element, rund das Zwanzigfache.** Die Autoren nennen für
  die Rechenzeit nur „vergleichbar mit vorhandenen MATLAB-Umsetzungen“; eine Zeit je Iteration habe
  ich nicht gefunden.
- **Aage et al., Nature 2017:** Giga-Voxel-Auflösung auf einem Supercomputer (PETSc). Zeigt, was
  geht, hilft einem PC nicht ([Nature](https://www.nature.com/articles/nature23911)).
- **PDE-Filter** (Lazarov und Sigmund, 2011): Der Filter wird als Helmholtz-Gleichung gelöst; seine
  Kosten und Matrixgröße hängen **nicht vom Filterradius** ab. Bei uns ist der Radius groß (7,7 mm =
  5 Voxel). Ob der Dichtefilter bei uns einen merklichen Teil von Zeit und Speicher kostet, ist
  **nicht gemessen** [A]. Einschränkung aus neuerer Arbeit: Für kleine Merkmale ist der PDE-Filter für
  Längenskalen-Grenzen weniger robust ([Arrieta u. a., 2025](https://arxiv.org/pdf/2507.16108)).
- **Mehrfachauflösung (MTOP, Nguyen und Paulino 2010):** Drei Gitter, ein gröberes für die
  Berechnung, ein feineres für Dichte und Entwurf; die Entwurfsauflösung steigt, **ohne das
  Rechengitter zu verfeinern** ([Zusammenfassung](https://collaborate.princeton.edu/en/publications/a-computational-paradigm-for-multiresolution-topology-optimizatio/),
  [adaptiv, Langelaar](https://arxiv.org/pdf/1811.09821)). Das ist der Weg, eine feine Mindestdicke zu
  erreichen, ohne die Elementzahl zu verfünffachen. Genauigkeit am dünnen Steg: [A], nicht geprüft.
- **Lösungswiederverwendung** (Amir, Bendsøe, Sigmund 2009; Krylov-Recycling, Wang, de Sturler,
  Paulino 2007): Die Lösung der letzten Iteration beschleunigt die nächste
  ([Übersicht](https://core.ac.uk/download/13746289.pdf)). Bei uns lösen die CG-Läufe der Optimierung
  schon mit 4 Schritten (`cg_zustand`); dort ist wenig zu holen.
- **Zusammenhang Last–Lager:** Schwimmende Inseln und abgerissene Lastpfade sind ein bekanntes Problem
  ([Übersicht zur Konnektivität, Coola, Aage, Sigmund 2025](https://arxiv.org/html/2501.09402v1));
  frühes Entfernen schwacher Elemente trennt Lastpfade; empfohlen wird, das Entfernen zu verzögern,
  bis die Topologie steht. Bei unserem Lauf schaltete die robuste Formulierung (b1n) nie ein, weil im
  erodierten Entwurf die Last an keinem Lager hing.

## 3. Folgerung

Zwei getrennte Probleme, die der Nutzer zusammen erlebt:

1. **Aufwand.** (a) Zwei Drittel der Zeit sind der Nachweis. (b) Die Optimierung braucht etwa das
   Zwanzigfache an Speicher je Element wie die matrixfreien Verfahren; dadurch ist auf einem 24-GB-PC
   (15 GB frei) bei etwa 1,1 mm Voxelkante Schluss, und die feine Mindestdicke ist nicht erreichbar.
2. **Ergebnisqualität.** Die Verbindung Last–Lager reißt bei 80 % Reduktion mit großem Filterradius;
   das ist eine Frage der Formulierung, nicht der Rechenleistung.

## 4. Mögliche Arbeitspakete (geschätzt, nicht beschlossen)

| Paket | Wirkung | Aufwand / Risiko |
|---|---|---|
| A. Nachweis beschleunigen oder auf Wunsch später rechnen (Knopf „Vorschau“ zur Vorgabe machen, Nachweis nach Bedarf nachstarten) | bis zu zwei Drittel der Zeit | klein; nur Bedienung, keine Änderung der Verfahren |
| B. Rechenlast des PCs begrenzen (niedrigere Priorität, weniger Kerne wählbar) | PC bleibt bedienbar, Lauf etwas langsamer | klein |
| C. Speicher je Element senken (matrixfreier Elementlöser mit geometrischem Mehrgitter, NumPy ohne neue Pakete) | etwa 5- bis 20-mal feiner bei gleichem Speicher [A] | groß, Löserkern wird neu; verlangt eine **Konzeptänderung** (Abschnitt Löser) |
| D. Mehrfachauflösung (grobes Rechengitter, feines Dichtegitter) | feine Mindestdicke bei weniger Elementen | groß, Genauigkeit an dünnen Stegen zu prüfen; Konzeptänderung |
| E. PDE-Filter statt Dichtefilter | Filterkosten unabhängig vom Radius | mittel; vorher messen, ob der Filter überhaupt ins Gewicht fällt |
| F. Verbindungsprüfung Last–Lager schon in der Optimierung (Entfernen schwacher Elemente verzögern, Zusammenhang erzwingen) | weniger abgerissene Ergebnisse | mittel; Formulierung, Konzeptänderung |

**Entscheidung beim Nutzer.** Reihenfolge und Umfang. Gemessen ist bisher nur Abschnitt 1; die
Wirkung von C bis F ist aus der Literatur geschätzt, nicht an unserem Code erprobt.

## 5. Nachtrag: Profil der Optimierung (24.11.2026, nach der Freigabe des Nutzers)

Der Nutzer hat gesagt: Das Konzept darf sich ändern, solange das Programm schneller wird und die
Physik genau bleibt. Vorher gemessen, wohin die Zeit einer Iteration geht (cProfile, Wandwinkel,
1,5 mm, 15 Iterationen ohne Nachweis, 4,1 s je Iteration; cProfile bläht Python-Schleifen auf, die
C-Anteile sind verlässlich):

| Teil einer Iteration | Zeit je Iteration | Anteil |
|---|---|---|
| Zustandsgleichung lösen (Mehrgitter-CG) | 1,3 s | 32 % |
| Rückwärtsrechnung (Ableitungen der Entwurfskette) | 0,5 s | 12 % |
| MMA-Schritt | 0,4 s | 9 % |
| Vorwärtsrechnung (Filter, Projektion) | 0,2 s | 4 % |
| Rest (Überhang, Brücken, Schreiben) | etwa 1,7 s | 43 % [A, aus der Differenz] |

**Korrektur zu Abschnitt 2.** Unser Löser ist nicht nur „angesammelte Matrizen“: `fem/matrixfrei.py`
wendet die Feinstufe matrixfrei an, `fem/mehrgitter.py` baut die Grobstufen als Galerkin-Matrizen mit
Tschebyschow-Glättung. Wohin die 8 bis 11 kB je Element genau gehen, ist **nicht aufgeschlüsselt**;
der Vergleich mit 0,5 kB (TOP3D_XL) bleibt als Größenordnung stehen, nicht als Ursache. Der
Mehrgitteraufbau je Iteration (Galerkin 0,7 s, Eigenwertschätzung 0,2 s) ist ein möglicher Hebel
(Vorkonditionierer über mehrere Iterationen wiederverwenden; verändert die Lösung nicht, nur die
Zahl der CG-Schritte [A]).

**Vergleich.** 4,1 s je Iteration bei 179.038 aktiven Elementen sind 23 µs je aktivem Element. Frühere
Messung (arbeitsstand): unsere 41 µs gegen 31 µs je Element bei einer fremden CPU-Software (Diotopo 1.0).
Pro Element liegen wir damit **auf Höhe anderer CPU-Programme**; schnelle Programme gewinnen durch
Grafikkarte, Cluster oder Cloud, nicht durch ein anderes Grundverfahren. Ein Schritt in dieser
Größenordnung (zwei- bis fünffach) braucht deshalb eine neue Rechenbasis (Grafikkarte), kein
Feintuning; das ist nicht beschlossen.

**Gebaut am 24.11.2026:** Paket B teilweise: Der Lauf rechnet im Fenster mit der Prioritätsklasse
„unter normal“ (`prioritaet.py`, nur Windows), damit der PC bedienbar bleibt. Gemessen nur im Test
(die Klasse wechselt und wird zurückgesetzt, auch nach einer Ausnahme); die Wirkung auf die
Bedienbarkeit am Wandwinkel ist **nicht gemessen**. Dabei hat der Test einen echten Fehler gezeigt:
ohne Typangaben für `ctypes` blieb die Priorität auf 64-Bit-Windows still unverändert.

## 6. Prüfung eines vorgelegten Beschleunigungsplans (24.11.2026)

Der Nutzer legte einen Plan aus anderer Quelle vor (Nachweis zuerst, Matrixaufbau, PARDISO,
`elementenergie`, später GPU). Gegen Code und Messungen geprüft, ohne etwas zu ändern:

- **Zahlen des Plans** (19,3 min Nachweis, 10,2 min Optimierung) stammen aus Abschnitt 1 dieser Notiz
  vor der Korrektur: Von den 19,3 min waren **13,3 min die Spannung am Original** (zweite Rechnung,
  inzwischen voreingestellt aus). Der eigentliche Nachweis dauerte 5,3 min: Vernetzen 211 s
  (67 %), Aufbau, AMG und CG zusammen 100 s (32 %).
- **Matrixaufbau (`tetraeder_fe.steifigkeitsmatrix`):** Es stimmt, dass je Block eine Matrix in
  Systemgröße zur Gesamtmatrix addiert wird. **Gemessen** (Wegwerfskript im Scratchpad, 162.907
  quadratische Tetraeder): heute 11,1 s, Sammeln und einmal Summieren 11,0 s, **Faktor 1,0**, Matrizen
  gleich bis 4e-16. Der Aufbau macht rund 3,5 % des Nachweises aus. **Kein Hebel.**
- **PARDISO:** Der Code unterstützt es (`LOESER`), `pypardiso` ist in der Umgebung **nicht
  installiert**. Bei 731.000 Freiheitsgraden (quadratische Tetraeder) rechne ich mit einem
  Speicherbedarf der Zerlegung, der über 15 GB frei liegt [A, nicht gemessen]; bei kleinen Netzen
  (unter 12.000 Freiheitsgraden) wird es schon genutzt.
- **`elementenergie` blockweise:** Der Hinweis auf das große (nel, 24)-Feld stimmt (`operator.py`).
  Im Profil der Iteration (Abschnitt 5) steht die Funktion nicht unter den größten Zeitposten;
  Gewinn für die Iterationszeit **unbelegt**, für die Speicherspitze plausibel.
- **Netzcache:** Hilft nur bei gleicher Form. Nach einer Laständerung ändert sich die optimierte Form,
  also fällt das Vernetzen wieder an [A].
- **Gut und zu übernehmen:** (1) Löservergleiche auf **demselben gespeicherten Netz**, damit kein
  zufällig leichtes Netz einen Gewinn vortäuscht; (2) Abnahme auf drei Ebenen (gleiche Gleichung,
  gleichwertiger Entwurf, Zeit mit gemessener Streuung der Referenz); (3) einen **erfolgreichen
  Lauf als Referenz** neben dem Wandwinkel, der in drei lose Teile zerfiel; (4) der GPU-Kern erst,
  wenn eine ganze Iteration auf der Karte läuft und die Zeit bis zum Bericht zählt.
- **Bestehende Liste:** Die vollständige Beschleunigungsplanung steht in
  `docs/beschleunigung_und_speicher.md` (Punkte T und S, darunter S13: Nachweis, Tempo und Speicher,
  „im Plan nach v2 vorgemerkt“; Kopfhalter 30 min im Nachweis). Diese Notiz ist eine Ergänzung,
  keine Konkurrenz; neue Punkte gehören dort hinein.

## 7. Vernetzer-Messversuch (24.11.2026)

Nur fTetWild (pytetwild 0.4.2), mit der Eingabe des Nachweises: vergröberte Haut (Wandwinkel 21.072
Dreiecke), Zielkante 2 mm, Hülle 0,001 x Diagonale, Vereinfachen an. Je Variante ein Parameter
geändert, sonst gleich. Rechner mit Priorität „unter normal“, sonst ruhig [A: Zeiten eher etwas zu
lang]. Wegwerfskript `vernetzer_messen.py` im Scratchpad, Zahlen in `vernetzer_ergebnisse.jsonl`.
Qualität q = mittleres Verhältnis eines Tetraeders (1 = gleichseitig).

**Wandwinkel** (Haut aus `examples/ergebnis/ergebnis.stl`, 129.358 mm³):

| Variante | Zeit | Tetraeder | q min | q 1 % | q 5 % | q Mittel | q < 0,1 |
|---|---|---|---|---|---|---|---|
| Basis (Optimieren an, 80 Schritte) | 208,8 s | 162.260 | 0,396 | 0,715 | 0,771 | 0,884 | 0 |
| Basis, wiederholt | 211,4 s | 161.883 | 0,379 | 0,716 | 0,772 | 0,884 | 0 |
| 20 Verbesserungsschritte | 185,6 s | 162.462 | 0,385 | 0,709 | 0,768 | 0,882 | 0 |
| 40 Verbesserungsschritte | 187,9 s | 162.876 | 0,398 | 0,708 | 0,766 | 0,881 | 0 |
| Abbruchenergie 20 statt 10 | 213,5 s | 162.863 | 0,376 | 0,713 | 0,770 | 0,883 | 0 |
| `coarsen` | 237,0 s | 104.347 | 0,300 | 0,506 | 0,614 | 0,814 | 0 |
| Optimieren aus | 18,2 s | 318.509 | 0,000 | 0,000 | 0,000 | 0,073 | 247.332 |

- **Streuung der Basis:** Zeit 1,2 %, Tetraederzahl 0,2 %. Am kleinen Teil (Druckstab, 2.050
  Dreiecke) sogar 3 % in der Tetraederzahl bei gleichen Einstellungen: fTetWild auf mehreren
  Threads ist **nicht bitgleich**. Für spätere Vergleiche gilt das als Streuung der Referenz.
- **Optimieren aus** ist elfmal schneller, aber das Netz ist **unbrauchbar** (Volumen 155.415 statt
  129.358 mm³, drei Viertel der Tetraeder mit q unter 0,1). Das bestätigt die feste Einstellung.
- **Weniger Verbesserungsschritte** sparen 10 bis 11 % (23 s), ohne messbaren Qualitätsverlust. Die
  Zeit hängt kaum an der Schrittzahl (20, 40 und 80 Schritte: 186, 188, 209 s): Der Aufwand steckt in
  den ersten Durchgängen, nicht in den späten.
- **Abbruchenergie 20:** kein Gewinn. **`coarsen`:** 36 % weniger Tetraeder, aber **langsamer** (237 s)
  und schlechtere Qualität (Mittel 0,81, q 5 % bei 0,61).
- Am Druckstab (10.800 Tetraeder) dieselbe Reihung: Optimieren aus 1,0 s gegen 3,3 s mit q unter 0,1
  bei 2.706 Elementen; `coarsen` 33 % weniger Tetraeder.

**Folgerung.** Mit den Einstellungen von fTetWild lässt sich der Nachweis um höchstens rund 10 %
des Vernetzens (23 von 316 s) kürzen; das lohnt keinen Eingriff. Der Hebel ist die **Zahl der
Tetraeder**: Das Vernetzen kostet rund 1,3 ms je Tetraeder, und das Lösen wächst mit der Zahl der
Freiheitsgrade. Weniger Tetraeder an den richtigen Stellen (Größenfeld über `bg_vertices`,
`bg_tets`, `bg_values`) würde beide Teile kürzen; ob die Spannungen dabei stimmen, muss ein
Vergleich zeigen (noch nicht gemacht).

**Einordnung.** Nach dem Ausschalten der Originalrechnung dauert der Nachweis 5,3 min von rund 18
min Gesamtlauf. Selbst ein Netz mit halb so vielen Tetraeder (Vernetzen und Lösen je halbiert) spart
rund 2,6 min, etwa 14 % des Laufs.
