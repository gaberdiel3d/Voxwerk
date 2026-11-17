<!-- Bericht eines Recherche-Agenten vom 17.11.2026 (Opus, hoch). Quelltext, README, Lizenz und Paper vom Agenten gelesen, vom Programmierer NICHT nachgeprüft. Unverändert übernommen. -->

# TOP3D_XL als Referenz für Voxwerk: Recherchebericht

Stand 17.11.2026. Nur gelesen, nichts ausgeführt. Kürzel der Quellen:

- **[C n]** = Zeile n in `TOP3D_XL.m`, Commit 46a631f vom 02.05.2026, https://github.com/PSLer/TOP3D_XL (Rohdatei mit 2049 Zeilen gelesen)
- **[R]** = README, **[L]** = LICENSE im selben Repository
- **[P S. n]** = Wang, Aage, Wu, Sigmund, Westermann: *Efficient large-scale 3D topology optimization with matrix-free MATLAB code*, SMO 68:174 (2025), DOI 10.1007/s00158-025-04127-3. Gelesen wurde die Verlagsfassung im TU-Delft-Repository (https://repository.tudelft.nl/record/uuid:b80f6d36-0742-40ea-9c62-ff296ae04860). Die Seitenzahlen sind die Zeitschriftenseiten „Page n of 16“. Der Arbeitstitel im README lautete „Scalable 3D Topology Optimization …“ [R Z. 7].
- **[W16 S. n]** = Wu, Dick, Westermann: *A system for high-resolution topology optimization*, IEEE TVCG 22(3), 2016, Preprint https://www.cs.cit.tum.de/fileadmin/w00cfj/cg/Research/Publications/2015/TopOpt/preprint.pdf
- **[SG]** = Wang et al.: *SGLDBench*, arXiv 2501.03068v2 (Mai 2025), https://arxiv.org/html/2501.03068v2
- **[PETSc]** = `LinearElasticity.cc` in https://github.com/topopt/TopOpt_in_PETSc

Mit „eigene Ableitung“ markierte Zahlen habe ich aus dem Code oder aus Quellwerten berechnet; gemessen sind sie nicht.

---

## 0. Kernaussagen

1. **Leere Voxel kommen in TOP3D_XL nicht ins FE-Modell.** Das Programm nummeriert nur die Voxel des Entwurfsgebiets kompakt (`eleMapBack = find(voxel)`), ebenso deren Knoten (`nodMapBack = unique(eNodMat)`). Die Zuordnung zwischen vollem Gitter und kompakter Nummerierung leisten int32-Tabellen [C 1684–1711]. E_min = 1e-6·E0 gilt nur für Elemente *innerhalb* des Gebiets [C 26].
2. **Feinste Stufe matrixfrei:** Es gibt eine einzige Ke (isotrop, geschlossene Formel), dazu einen Skalierungsvektor E_e. Das Produkt läuft in drei Schritten: Gather in eine Elementmatrix (Ne×24), eine Matrixmultiplikation mit Ke, Scatter per `accumarray`. Die Elemente werden in Blöcken zu 10^7 verarbeitet [C 641–726; P S. 6–7, 9].
3. **Mehrgitter:** Die Grobstufen entstehen nach Galerkin, aber elementweise (24×24 je Grobelement) und in jeder Optimierungsiteration neu. Der erste Vergröberungsschritt ist 4:1 („non-dyadic“), alle weiteren 2:1. Als Glätter dient nur eine Diagonalrelaxation ohne Matrix-Vektor-Produkt auf den Grobstufen („Adapted“). Die gröbste Stufe wird mit Cholesky gelöst. PCG läuft bis zu einem relativen Residuum von 1e-3 [C 30–35, 747–781, 919–1066; P S. 5–6].
4. **Die Kimi-Aussage stimmt, gilt aber nur unter Randbedingungen:** 128 Mio. Hexaeder auf 64 GB RAM ohne GPU [P S. 1, Abstract]. Das war ein *voller Quader* (Cantilever 800×400×400), isotrop, mit einem Lastfall, double, auf einem Xeon W-2235 mit 6 Kernen [P S. 9, 11, Tab. 1]. Daraus folgt eine Obergrenze von **≤ 0,5 GB je Mio. Elemente**. Den gemessenen Spitzenspeicher nennt das Paper nicht.
5. **Gegenüber Voxwerk fehlen:** Anisotropie, Festigkeitsbedingung, Überhang, Mindestdicke. Für TO wird OC verwendet, MMA nur für Porous Infill. Die Lizenz ist **BSD-2-Clause** [L]; Wiederverwendung ist mit Copyright-Hinweis erlaubt. Der Code ist reines MATLAB in einer Datei mit 2049 Zeilen, ohne MEX, CUDA oder gpuArray.

---

## 1. Voxeldaten, Freiheitsgrade, leere Elemente (wichtigste Frage)

**Feinste Stufe.** Eingabe ist ein logisches Feld (ny, nx, nz) oder eine `.TopVoxel`-Datei mit der Liste der Vollvoxel [C 448–500, 529–535].

- Das Gitter wird mit *leeren* Voxeln auf Vielfache von 2^L aufgefüllt [C 1659–1671]. Das kostet nichts, weil leere Voxel nicht ins Modell kommen [P S. 8, Abschn. 6.1].
- Die kompakte Nummerierung besteht aus vier Tabellen:
  - `eleMapBack` = int32-Liste der Vollvoxel-Indizes im vollen Gitter [C 1685–1687].
  - `eleMapForward` = int32-Feld über *alle* Gittervoxel, 0 für leer, sonst kompakter Index [C 1688–1689].
  - Die Knoten des Gitters werden zuerst voll nummeriert (y am schnellsten, dann x, dann z [C 1693]). Danach gilt `nodMapBack = unique(eNodMat)` und `nodMapForward` = int32-Feld über alle Gitterknoten [C 1703–1711].
- `eNodMat` (Ne×8, int32) wird anschließend in kompakte Knotennummern umgeschrieben [C 1709–1711].
- Freiheitsgrade: 3·Knoten, verschränkt (x, y, z je Knoten) [C 1705, 1326–1328].
- Lasten, Lager und passive Elemente aus der Datei werden über `nodMapForward` bzw. `eleMapForward` in die kompakte Nummerierung übersetzt [C 510, 520, 527].
- Zurück ins Gitter geht es nur bei der Ausgabe: `V(eleMapBack) = dichte` [C 564–570].
- Der Volumenanteil bezieht sich auf die Elemente des Gebiets: `V = sum(xPhys)/numElements` [C 128].

**Speicher der Tabellen** (eigene Ableitung): 4 B je Gittervoxel und 4 B je Gitterknoten für die Forward-Felder, 32 B je Vollelement für `eNodMat`. Ein leerer Umschlagkasten kostet also nur etwa 8 B je Leervoxel.

**Grobstufen bei beliebigem Gebiet** [C 1076–1218; P S. 8–9, Abschn. 6.1, Abb. 6]:

- Ein Grobelement existiert genau dann, wenn mindestens ein Kindelement voll ist [C 1152, 1176–1181].
- Leere Kinder innerhalb eines Grobelements gehen mit *Steifigkeit null* in die Galerkin-Summe ein [C 960, 985–991]. Ihre Knoten werden nicht simuliert [P S. 9]. Es entstehen also keine zusätzlichen Freiheitsgrade.
- Für die Übertragung baut der Code eine Zwischennummerierung der Feinknoten, die auch die Knoten leerer Kinder in nichtleeren Grobelementen enthält (`intermediateNumNodes`). Dazu kommen die Abbildung `solidNodeMapCoarser2Finer` auf die echten Feinknoten [C 1152–1173] und die Elementliste `elementUpwardMap` (Grobelement → 8 bzw. 64 Kinder, 0 = leer) [C 1115, 1180–1181].
- Begründung im Paper: einheitliche Datenlage je Element und gleichförmiger Speicherzugriff [P S. 9].

**Für Voxwerk.** Das entspricht genau der Zone „leer“ (Dichte 0, keine Variable). TOP3D_XL wirft solche Voxel ganz aus dem Modell und verwendet nicht E_min. Bei 63 % leeren Voxeln würde Voxwerk entsprechend 63 % der Elemente und ungefähr ebenso viele Knoten einsparen (eigene Ableitung).

**Nicht belegt:** Ob TOP3D_XL auf abgetrennte Teilgebiete prüft, die ohne Lager nach dem Entfernen frei schweben und K singulär machen würden. Im Code habe ich dazu nichts gefunden.

## 2. Matrixfreies Matrix-Vektor-Produkt

- **Elementmatrix.** Ke wird einmal aus der geschlossenen isotropen Formel berechnet (ν = 0,3) und mit `cellSize_` skaliert [C 1254–1292]. Ke(ρ) = E_e·Ke0, gespeichert sind also nur Ke0 und der Vektor E_e [P S. 5–6, Gl. 10].
- **Ablauf auf der feinsten Stufe** [C 683–726; P S. 6–7, Abb. 4]:
  1. Gather: `subDisVec(:,1:3:24) = u_x(eNodMat)` usw. ergibt eine Matrix Ne×24.
  2. `subDisVec*Ke` ist eine einzige BLAS-Matrixmultiplikation (Ne×24)·(24×24).
  3. Spaltenweise Skalierung mit E_e.
  4. Scatter per `accumarray(eNodMat(:), …)` je Raumrichtung.
- **Speicher und Blockung.** Die Elementmatrix [u_e] braucht 24·8·Ne Byte, bei 512³ also 24 GB. Deshalb arbeitet der Code in Blöcken zu 10^7 Elementen (≈ 1,8 GB), die nacheinander abgearbeitet werden [P S. 9, Abschn. 6.2; C 647, 687–722].
- **Schreibkonflikte und Parallelisierung.**
  - `accumarray` und die Indizierung laufen in MATLAB einfädig; die Schritte 2 und 3 werden automatisch parallelisiert [P S. 8]. Schreibkonflikte entstehen also nicht, weil der Scatter seriell läuft.
  - Das Paper nennt die einfädige Indizierung als Hauptengpass [P S. 13].
  - Das elementbasierte Produkt ist etwa doppelt so langsam wie MATLABs `sparse`-Produkt, skaliert aber linear und passt in den Speicher [P S. 7, Abb. 5].
  - Ein knotenbasierter Ansatz war in MATLAB langsamer [P S. 6].
- **Kein GPU, kein MEX, kein single.** Eine Suche im Code nach `gpuArray`, `mex` und `single` ergibt nichts. Parallel ist nur `parfor` mit `parpool('threads')` beim Aufbau der Grobstufen [C 956–957, 982–983, 1401–1402]. GPU und MEX nennt das Paper ausdrücklich als künftige Arbeit; GPU sei durch den VRAM begrenzt [P S. 13].
- **Randbedingungen.**
  - Nach Amir et al. 2014 bekommen nur Elemente mit gesperrten Freiheitsgraden eigene Elementmatrizen. In `KeFree` sind Zeilen und Spalten der gesperrten Freiheitsgrade 0; `KeFixed` hat die Diagonale 1/(Zahl der Nachbarelemente), damit die assemblierte Diagonale 1 wird [C 1338–1437; P S. 5, Abb. 3].
  - Im Produkt werden diese Elemente in einer Schleife ersetzt [C 703–715].
  - Laut Paper verschlechterte das Nullsetzen gesperrter Werte *nach* dem Scatter die Konvergenz [P S. 6–7].

## 3. Geometrisches Mehrgitter

| Punkt | TOP3D_XL | Beleg |
|---|---|---|
| Stufenzahl | Vollvoxel so lange durch 8 teilen, bis < 50 000; mindestens 3, dann +1; mit non-dyadic −1 | C 33, 1653–1662, 1085–1086 |
| Nicht-Zweierpotenzen | Mit Leervoxeln auf Vielfache von 2^L auffüllen | C 1659–1671; P S. 8 |
| Vergröberung | 1. Schritt 4:1 (Stufe 2 der dyadischen Folge wird übersprungen), danach 2:1 | C 1092–1096; P S. 5–6; Idee aus W16 S. 7 |
| Übertragung | Trilinear, elementweise: 27×8 bzw. 125×8 Gewichte je Grobelement; Mehrfachknoten werden durch `transferMatCoeffi` gemittelt; globales P wird nie aufgebaut | C 783–814, 1163–1167, 1768–1798; P S. 8 |
| Grobmatrizen | Galerkin elementweise: K_e^(l+1) = P_eᵀ (Σ Kinder) P_e, als 24×24 je Grobelement, **jede Optimierungsiteration neu** | C 919–996, 118; P S. 5, Gl. 8; S. 8 |
| Trick Stufe 2 | Für Grobelemente ohne Lager gilt K_c = Σ_k E_k·T_k mit vorab berechneten 64 Schablonen T_k = P_eᵀ K0(Position k) P_e | C 950–954, 972–976 |
| Glätter (Standard) | Gedämpfter Jacobi; ω = 0,65 im Paper, 0,6 im Code | P S. 4; C 32 |
| Glätter (Voreinstellung „Adapted“) | Je Stufe nur x_l = ω·D_l⁻¹·r_l vorher und nachher; r wird *direkt* restringiert, ohne r − Kx; auf den Grobstufen kein K·u | C 34, 757–778; P S. 6, Gl. 9 |
| Gröbste Stufe | Sparse assembliert, `chol(...,'lower')` mit Permutation, jede Iteration neu | C 1052–1065; P S. 5 |
| Gespeichert | Bei „Adapted“ nur Diagonalen D_l der Stufen 2…L−1, keine K_l | C 997–1017; P S. 6, S. 10 |
| PCG | tol 1e-3 (relatives Residuum), maxIT 800 im Code bzw. M = 600 im Paper; Startwert = U der Vorgängeriteration | C 30–31, 600–639, 121; P S. 9 |
| Filter-PCG | Helmholtz-PDE-Filter matrixfrei, Jacobi-PCG, tol 1e-4 | C 816–917, 891 |

**Eigene Ableitung zu „Adapted“.** Der Vorkonditionierer ist faktisch additiv:

B = Σ_l P_l (2ω D_l⁻¹) P_lᵀ + P_L K_L⁻¹ P_Lᵀ

B ist symmetrisch positiv definit und damit für CG zulässig. Je PCG-Iteration kostet er genau ein feines K·u. Der Standard-V-Zyklus braucht dagegen drei K¹·u [P S. 6].

**Konvergenzzahlen.**

- Die Iterationen je Optimierungsschritt für Femur (≈ 4,7 Mio.) und Molar (≈ 8,2 Mio. Elemente) stehen nur in den Diagrammen Abb. 8 und 9 [P S. 9–10]. Konkrete Zahlen lassen sich aus dem Text nicht entnehmen; **nicht belegt**.
- Qualitativ: „Adapted“ braucht die meisten Iterationen, aber die kürzeste Zeit. Porous Infill braucht mehr Iterationen als TO [P S. 10–11].
- Auch mit tol 1e-12 konvergiert das Verfahren [P S. 12, Abb. 11].
- SGLDBench (gleiche Gruppe, gleicher Rechner): 41 Iterationen bei 1e-3 für einen vollen Cantilever mit 159 Mio. Elementen [SG, IV-A].

**Zum Vergleich PETSc** (Aage 2015):

- K wird explizit assembliert (`MatSetValuesLocal`).
- FGMRES mit rtol 1e-5 und PCMG mit Galerkin (`PC_MG_GALERKIN_BOTH`).
- Glätter: GMRES(4) mit SOR; gröbste Stufe GMRES+SOR [PETSc, Abruf über Zusammenfassung, Zeilen ungefähr 548–621].

## 4. Speicher, Genauigkeit, Laufzeit, Hardware

**Hardware und Genauigkeit.**

- Alle Paper-Beispiele liefen auf Intel Xeon W-2235 (6 Kerne, 3,8 GHz), 64 GB RAM, Windows, MATLAB R2023b [P S. 9].
- Genauigkeit double, Indizes int32 [P S. 9, „8 indicates double“; C durchgehend].

**Speicher.**

- **128 Mio. Elemente** (R800 = 800×400×400) laufen auf 64 GB [P S. 1, S. 11, Tab. 1 S. 12]. Daraus folgen höchstens **0,5 GB je Mio. Elemente**. Der Spitzenwert ist **nicht belegt**.
- Expliziter Vergleich im Paper [P S. 11]:
  - Ferrari/Sigmund 2020 (explizit, MEX-Assemblierung): Speicherabbruch bei R192 (1,77 Mio.).
  - Amir 2014: Abbruch bei R300 (6,75 Mio.).
- Elementmatrizen der Stufe 2 bei 512³ (dyadisch) brauchen ≈ 72 GB [P S. 5]. Deshalb gibt es den 4:1-Sprung.
- Eigene Ableitung aus dem Code:
  - Feinste Stufe ≈ 0,3–0,5 kB je Element. Das ergibt sich aus `eNodMat` 32 B, etwa 10 Knotenvektoren zu 24 B, etwa 10 Elementvektoren zu 8 B und den Gitter-Tabellen.
  - Dazu Stufe-2-Ks mit 4608 B je Grobelement, also 4608/64 = 72 B je Feinelement. Das sind 9,2 GB bei 128 Mio. Elementen, temporär in `Solving_AssembleFEAstencil`.
  - Dazu einige GB Blockpuffer (10^7×24×8 B ≈ 1,9 GB plus Kopien).
- Wu 2016 auf GPU [W16 S. 7, Tab. 1 S. 13]:
  - 2,4 kB je Element für den Ansatz von Dick et al.
  - Mit on-the-fly-Stencil und 4:1: Bunny 11,79 Mio. Elemente mit 1531 MB (≈ 0,13 GB/Mio.), Neptune 14,19 Mio. mit 4050 MB.

**Laufzeit.**

| Beispiel | Elemente | Zeit | je Element und Iteration (eigene Ableitung) | Quelle |
|---|---|---|---|---|
| GE Bracket TO, 4 Lastfälle, 50 Schritte | ≈ 11 Mio. | 7,6 h | ≈ 50 µs (≈ 12 µs je Lastfall) | P S. 12–13 |
| GE Bracket Porous Infill, 300 Schritte | ≈ 11 Mio. | 144 h | ≈ 157 µs | P S. 13 |
| Cantilever TO (SGLDBench), 1 Lastfall | 128–130 Mio. | ≈ 45 min je Iteration | ≈ 21 µs | SG IV-A |
| Wu 2016, Neptune, GPU Tesla C2070 (6 GB) | 14,19 Mio. | FEM 569,8 s für 23 Iterationen | ≈ 1,7 µs | W16 S. 10, 13 |

Die Zeitkurven R48 bis R800 aus Abb. 1 [P S. 2] liegen nur als Grafik vor; die Zahlenwerte sind **nicht belegt**.

**Vergleich mit Voxwerk.** Voxwerk braucht rund 55 µs je Element und Iteration. Das liegt in derselben Größenordnung, obwohl Voxwerk mehr rechnet (Festigkeit, Überhang). Beim Speicher liegt der Unterschied bei etwa Faktor 25–30 (12–16 vs. ≤ 0,5 GB je Mio.).

## 5. Was fehlt gegenüber Voxwerk, was ist übertragbar

**Fehlt in TOP3D_XL:**

- Anisotropie: nur isotrop, E = 1, ν = 0,3 [C 24–25, 1254–1292; P S. 9].
- Festigkeitsbedingung: keine. Auch SGLDBench wertet von Mises nur zur Darstellung aus [SG III-C1].
- Überhang und Mindestdicke: fehlen. Wu 2016 hatte eine Mindestdicke über Projektion [W16 S. 8, Abschn. 6.1].
- Optimierer: OC für TO, MMA (Übersetzung der C-Version von Aage) nur für Porous Infill mit einer p-Norm-Bedingung [C 144–153, 353–369, 1800 ff.; P S. 3].
- Filter: PDE-Filter, bei TO auf Sensitivitäten [C 135–137].
- Passive Elemente: Dichte 1, aber anders als bei Voxwerks „fest“ **zählen sie zum Volumen** [C 128, 145, 150, 165].
- Mehrere Lastfälle: gewichtete Summe, je Lastfall ein eigener Löserlauf [C 597; P S. 13].

**Übertragbar** (Ideen, beschrieben, ohne Code zu kopieren; BSD-2 würde Übernahme mit Hinweis ohnehin erlauben [L]):

1. **Kompakte Nummerierung, Leer-Zonen raus aus dem FE-Modell.** Dazu gehören Forward-/Back-Tabellen und das Auffüllen auf 2^L mit Leervoxeln. Grobelemente gibt es nur dort, wo mindestens ein Kind belegt ist [Abschn. 1].
2. **Ke0 mal Skalar auch bei Anisotropie.** Ist C in Druckkoordinaten für alle Elemente gleich und skaliert SIMP den ganzen Tensor, dann gilt K_e = E_e·Ke0 weiter. Ob Voxwerk elementweise verschiedene Ke hat (feste Zonen, Orientierungen), ist **zu prüfen**.
3. **Gather–GEMM–Scatter in Elementblöcken** statt einer expliziten CSR-Matrix auf der feinsten Stufe. Bei Voxwerk entfiele dann die CSR-Matrix der feinsten Stufe (0,88 GB bei 318 000 Elementen).
4. **Grobe Galerkin-Matrizen per Schablonensumme:** K_c = Σ_k E_k·T_k, also eine Matrixmultiplikation (N_c×64)·(64×576). Elementweise Galerkin wie in TOP3D_XL [C 950–976].
5. **4:1 im ersten Schritt** gegen den Speicher der zweiten Stufe [P S. 5–6; W16 S. 7].
6. **Diagonaler additiver Vorkonditionierer** als Messvariante gegen Voxwerks Chebyshev-Glätter. Nur nach Messung, denn die Iterationszahl steigt [P S. 6, 10].
7. **Randbedingungen über modifizierte Elementmatrizen** nach Amir 2014 [C 1338–1437].

## 6. Aufwand und Codeumfang

- Das Repository enthält `TOP3D_XL.m`, `README.md`, `LICENSE`, `figs/` und `.gitignore`; 19 Commits, der letzte am 02.05.2026 („convergence optimization for arbitrary cell size“) (GitHub-Seite und API).
- Eine einzige MATLAB-Datei mit **2049 Zeilen** und etwa 35 Funktionen. Davon entfallen rund 250 Zeilen auf MMA ab Z. 1800 [C].
- Es gibt keine C/MEX- oder CUDA-Kerne. Das Tempo kommt aus BLAS-Matrixprodukten und `accumarray` [P S. 7–8, 13].
- Die Datensätze Femur, Molar und GE Bracket liegen extern; der Link gilt nur bis 25.11.2026 [R Z. 35].

## 7. Folgearbeiten

- **SGLDBench** (Wang, Bukenberger, Niedermayr, Neuhauser, Westermann, Wu; arXiv 2501.03068, 2025):
  - gleicher elementbasierter matrixfreier MATLAB-Mehrgitterlöser [SG III-B];
  - bis ≈ 160 Mio. Elemente für ein Spannungsfeld, auf 64 GB;
  - der CUDA-Löser von Wu 2016 schafft auf einer RTX 2070 (8 GB) höchstens 45 Mio. Elemente und ist im Vergleichsfall etwa 7× schneller (91 s gegenüber 610 s); die genaue Fallgröße habe ich nicht geprüft [SG IV-A];
  - nur Compliance-TO, keine Festigkeitsbedingung;
  - der Code wurde angekündigt, ein Link fehlt.
- Eine Arbeit derselben Autoren aus 2025/2026 zu matrixfreier TO **mit Festigkeitsbedingung oder auf GPU** habe ich nicht gefunden (**nicht belegt**; die Suche war begrenzt).
- Verwandt aus der DTU-Gruppe (Aage, Sigmund): Träff et al., CMAME 410 (2023), GPU-Codes. Laut Sekundärquelle wurden 65,5 Mio. Elemente in etwa 2 h auf einer GPU gerechnet (https://www.bohrium.com/paper-details/simple-and-efficient-gpu-accelerated-topology-optimisation-codes-and-applications/854377253495111680-3776). Die Primärquelle habe ich nicht gelesen.

## 8. Prüfung der Kimi-Aussage

„Bis zu 128 Mio. Hexaeder auf einem PC mit 64 GB RAM ohne GPU“: **zutreffend** [P S. 1 Abstract; S. 11; Tab. 1 S. 12: R800 = 128 000 000]. Randbedingungen [P S. 9, 11]:

- voller Quader-Cantilever 1,0×0,5×0,5, also kein leerer Umschlagkasten;
- isotrop, ein Lastfall, OC, 50 Schritte, V0 = 0,12, PDE-Filter;
- tol 1e-3, double, Blockgröße 10^7;
- Xeon W-2235 mit 6 Kernen, MATLAB R2023b; eine GPU wurde nicht verwendet.

Laufzeit je Iteration bei R800 laut SGLDBench etwa 45 min [SG IV-A]. Im Paper selbst steht sie nur grafisch in Abb. 1.

**Abweichungen zwischen Paper und Code:** Jacobi-ω 0,65 im Paper gegenüber 0,6 im Code [P S. 4; C 32]; M = 600 im Paper gegenüber maxIT = 800 im Code [P S. 9; C 31]. Der Code wurde nach der Veröffentlichung noch geändert (Commits bis Mai 2026).
