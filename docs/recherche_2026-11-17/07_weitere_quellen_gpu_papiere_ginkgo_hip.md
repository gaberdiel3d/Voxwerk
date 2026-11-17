<!-- Bericht eines Recherche-Agenten vom 17.11.2026. Quellen vom Agenten gelesen, vom Programmierer NICHT nachgeprüft; einige Angaben stammen aus Zusammenfassungen des Abruf-Werkzeugs. Unverändert übernommen. -->

# Recherche: Quellen aus der KI-Analyse (Stand 17.11.2026)

Methode: Seiten per Abruf gelesen; ein Teil der Angaben stammt aus einem Zusammenfassungsschritt des Abruf-Werkzeugs (kleines Modell), nicht aus eigenem Volltext. Eigene Rechnungen sind als solche markiert.

## 1a. arXiv 2604.18020 (existiert)
- Titel: "Matrix-Free 3D SIMP Topology Optimization with Fused Gather-GEMM-Scatter Kernels". Autoren: Shaoliang Yang, Jun Wang, Yunsheng Wang. Eingereicht 20.04.2026, v1, cs.CE/cs.DC. Link: https://arxiv.org/abs/2604.18020 (HTML: https://arxiv.org/html/2604.18020)
- Hardware: eine NVIDIA RTX 4090 (24 GB, 1008 GB/s), Windows, Python 3.11, CuPy 13.6 (ein verschmolzener CUDA-Kernel per Laufzeitkompilierung). Nur CUDA, keine CPU-Variante.
- Genauigkeit: überwiegend FP32, gegen FP64 verglichen. Compliance-Abweichung FP32 gegen FP64 etwa 0,1 bis 0,2 % bis 1 Mio. Elemente, 0,97 % bei 2 Mio.; an einer Stelle nennt der Text 2,46 % für den verschmolzenen Pfad bei 2 Mio. (Zahlen im Text nicht ganz einheitlich). BF16 unbrauchbar (44 bis 54 % Fehler).
- Optimierer: Optimality Criteria (OC) mit Bisektion, kein MMA. Löser: Jacobi-PCG (kein Mehrgitter), Warmstart, Toleranz 1e-5, Deckel 1000 Iterationen.
- Speicher (Grafikspeicher): etwa 5,0 GB bei 2 Mio. Elementen; 10,07 GB bei 4,9 Mio. (verschmolzen), 11,06 GB (FP64). Die Arbeit nennt keinen Wert je Element. Eigene Rechnung: etwa 2,1 bis 2,5 KB je Element. Das ist viel, weil Vektoren, Puffer und Bibliotheksspeicher mitzählen; der matrixfreie Operator allein ist nicht der Treiber.
- Tempo: nur Gesamtzeiten für 120 SIMP-Iterationen. Eigene Rechnung: 216k Elemente etwa 0,15 s/Iter., 4,9 Mio. etwa 8,3 s/Iter.; Torsion (499k) etwa 1,2 s/Iter. (110 von 120 Iterationen am CG-Deckel). Speedup 4,6 bis 7,3x gegen eine gemischtgenaue Basis, 2,3 bis 4,6x gegen FP32 in drei Stufen; Matvec allein 8,9 bis 13,8x.
- Code: Repository genannt (https://github.com/nbbllxx0/Fused-Gather-GEMM-Scatter-Kernels), laut Arbeit "wird veröffentlicht"; Existenz und Lizenz des Repositories nicht geprüft/nicht belegt. Die Arbeit selbst steht unter CC BY-NC-ND 4.0 (gilt nicht automatisch für den Code).
- Kernaussage zur Kernel-Zusammenfassung des Nutzers: bestätigt (Einsammeln, Elementmatrix, Rückschreiben in einem Kernel). Gewinn kommt aus eingesparter Speicherbandbreite, nicht aus weniger Speicherplatz.

## 1b. arXiv 2611.12027 "TOF3D" (existiert)
- Titel: "An open source Python code for three-dimensional topology optimization in single precision on a consumer GPU". Autoren: Pedrini, Andrade, Ferro. Eingereicht 09.11.2026, cs.CE/cs.MS. Link: https://arxiv.org/abs/2611.12027
- Taichi 1.7.4 (CUDA-Backend), NumPy/SciPy nur für Ein-/Ausgabe und gröbste Mehrgitterstufe. float32. Code laut Text unter MIT-Lizenz, hinterlegt auf Zenodo (https://doi.org/10.5281/zenodo.24050327; Link selbst nicht geöffnet, kein GitHub-Link). Paper CC BY 4.0.
- RTX 3060 (12 GB). Optimierer: MMA (Svanberg; dualer Teil per Newton auf der GPU). Löser: matrixfreies CG mit geometrischem Mehrgitter (Galerkin, Block-Jacobi-Glätter, 1 V-Zyklus, gröbste Ebene dichtes Cholesky auf CPU), Rückfall auf Block-Jacobi-PCG nach 500 Iterationen.
- Speicher (Arbeit nennt GiB, Bytes/Element eigene Rechnung): 4,2 Mio. Elemente 1,33 GiB (etwa 340 B/Element); 33,5 Mio. 9,43 GiB (etwa 302 B/Element). Eine Iteration bei 33,5 Mio. Elementen etwa 15 s. Vier Problemklassen (Spannung, Robust, Mechanismen, Knochenstrukturen); Abgleich mit Ansys APDL.
- Verhältnis zu 1a: unabhängig. TOF3D zitiert 2604.18020 nicht (Literatur: Wu 2016, Träff 2023). Beide matrixfrei, FP32, Python+GPU, aber unterschiedliche Technik (Taichi/MMA/Mehrgitter gegen CuPy-Kernel/OC/Jacobi). Die Nummer 2611.12027 und das Datum (9.11.2026) sind belegt, die Angabe "MIT, Taichi, float32" stimmt.
- Wichtig: TOF3D ist etwa 7x sparsamer je Element als 1a (etwa 300 gegen etwa 2100 B). Beide Werte sind GPU-Speicher; Vergleichbarkeit (was mitgezählt wird) nicht geprüft.

## 2. Ginkgo
- https://ginkgo-project.github.io/ : C++17-Bibliothek für dünnbesetzte lineare Algebra. Backends: CUDA, HIP (AMD), SYCL/DPC++, OpenMP. Lizenz: "permissiv" laut Seite; konkrete Lizenz (BSD-3 vermutet) nicht belegt, LICENSE-Datei nicht gelesen.
- Windows: Installationsdokumentation nennt MSVC (Visual Studio 2019 oder neuer) und eine Windows-Bauanleitung; HIP-Backend unter Windows nicht belegt (CMake-Suche nach /opt/rocm bzw. HIP_PATH).
- Python: pyGinkgo (Helmholtz-AI-Energy, arXiv 2510.08230, https://arxiv.org/html/2510.08230v1), pybind11; zeigt COO/CSR/Dense, direkte Löser, GMRES. pip-Installation baut Ginkgo selbst (lang, speicherintensiv); Windows nicht erwähnt, matrixfreie LinOps/Mehrgitter in Python nicht belegt.
- Mehrgitter: laut Helmholtz-Softwareseite vorhanden (https://helmholtz.software/software/ginkgo). Matrixfreie Operatoren (eigene LinOp-Klasse in C++): Ginkgos Grundkonzept ist LinOp, aber hier nicht belegt gelesen.
- RX 5700 unter Windows: praktisch nein, siehe 3. Auf der CPU (OpenMP) wäre Ginkgo nutzbar, bringt für ein Python-Programm aber C++-Bau und Windows-Aufwand.

## 3. HIP und ROCm für RDNA1
- HIP Porting Guide: https://rocm.docs.amd.com/projects/HIP/en/latest/how-to/hip_porting_guide.html (existiert): Portierung von CUDA nach HIP mit hipify-clang/hipify-perl; reine Portierungshilfe, keine Aussage zur Kartenunterstützung.
- Windows: Systemanforderungen HIP SDK 7.1.1 (https://rocm.docs.amd.com/projects/install-on-windows/en/docs-7.1.1/reference/system-requirements.html): RX 5700 (gfx1010) nicht aufgeführt, damit laut AMD nicht offiziell unterstützt. Einziger RDNA1-Eintrag Radeon PRO W5500 (gfx1012): Runtime, HIP SDK, Debugger jeweils nicht unterstützt. Aktuelle Tabelle für ROCm 7.2 und später nicht gelesen.
- Linux: kein offizieller Beleg für gfx1010 in ROCm 7. Nur Community: Umgehung HSA_OVERRIDE_GFX_VERSION=10.3.0 ist laut ROCm-Betreuern nur zum Debuggen und auf RDNA1 unsicher; inoffizielle Bauprojekte (z. B. https://github.com/TheTrustedComputer/ROCm-RDNA1, ROCm 5.x-Zeit). Ein Forenbeitrag nennt gfx1010-Tensile-Bibliothek in ROCm 6.3.3 (nicht geprüft).
- Fazit (belegt für Windows, Linux nur Community): RX 5700 nicht tragfähig für HIP.

## 4. SolidWorks "Analysis solvers"
- Die genannte 2019-Seite (help.sworks.com) war nicht abrufbar (Verbindung abgelehnt); die help.solidworks.com-Seiten lieferten über den Abruf nur Navigation. Belege nur aus Suchtreffern, Wortlaut nicht selbst geprüft: Hilfe 2014 (https://help.solidworks.com/2014/English/SolidWorks/cworks/c_Analysis_Solvers.htm): Direct Sparse 1 GB RAM je 200.000 Freiheitsgrade, FFEPlus (iterativ) etwa 2.000.000 Freiheitsgrade je GB; Hilfe 2024 nennt für FFEPlus ebenfalls 2 Mio./GB. Reicht der RAM nicht, nutzt der Löser die Festplatte; sehr große Schreibmengen machen den Lauf extrem langsam. "Large Problem Direct Sparse" geht über den RAM hinaus, ist laut SolidPractices fast immer der langsamste. Direct Sparse läuft mit 2023 aus (Nachfolger Intel Direct Sparse).
- Einordnung: Faktor 10 Speichervorteil iterativ gegen direkt, bezogen auf Freiheitsgrade (1 Element etwa 3 Freiheitsgrade im Hexaedergitter). 2 Mio. FG/GB sind etwa 500 B/FG; im Wortlaut der 2019-Seite nicht belegt.

## 5. Siemens/Altair
- Abschluss der Übernahme: Pressemitteilung 26.03.2025, München, "Siemens acquires Altair to create most complete AI-powered portfolio of industrial software" (PDF: https://assets.new.siemens.com/siemens/assets/api/uuid:5128c5fd-76ba-41cf-bb2e-7e6926362226/HQCOPR202503247128EN.pdf; nur über Suchtreffer, nicht geöffnet). Wert etwa 10 Mrd. USD Unternehmenswert. Presse: https://www.nafems.org/about-us/media/news/industrynews1003/siemens-completes-10-billion-acquisition-of-altair-engineering/ . Datum aus der Suche, Wortlaut nicht selbst gelesen. Für das Programm ohne Bedeutung.

## Nutzen für ein Python-Voxel-SIMP auf CPU (Windows, 24 GB, weniger Speicher je Element)
Belegt:
- TOF3D (1b) ist die einzige Quelle mit niedrigem, gemessenem Speicher je Element (etwa 300 B bei FP32, matrixfrei, Mehrgitter) und freiem Code (MIT). Das ist die Größenordnung des Ziels; der Aufbau (matrixfreier Operator, Mehrgitter-CG, kein assemblierte Matrix) lässt sich unabhängig von der GPU nachbauen. Caveat: Zahlen sind GPU-Speicher, Taichi/CUDA, und die Arbeit ist 8 Tage alt.
- 2604.18020 (1a) zeigt: Gewinn des verschmolzenen Kernels ist Bandbreite, nicht Speicher (2 KB/Element). Für Speicher je Element wenig, für Tempo nur als Kernidee (Einsammeln, Multiplikation, Rückschreiben in einem Durchlauf), was auf der CPU etwa dem Numba-Element-Kern entspricht.
- SolidWorks (4): iterativ braucht etwa Faktor 10 weniger RAM als direkt (nur Suchtreffer-Belege).
- Ginkgo, HIP/ROCm, Siemens: für dieses Ziel nicht nützlich; RX 5700 unter Windows nicht unterstützt.
Vermutung (nicht belegt):
- Auf der CPU könnte ein Numba-Kern des matrixfreien Operators mit float32 und geometrischem Mehrgitter-Vorkonditionierer den Speicher je Element in die Größenordnung von TOF3D bringen; ob das auf der CPU dasselbe Tempo und die erwartete Konvergenz ergibt, muss gemessen werden. Reihenfolge der Nützlichkeit: TOF3D, dann 2604.18020, dann alles andere.
- Für anisotropes Material und feste/leere Zonen (unser Fall) sagen beide Arbeiten nichts; das wird dort nicht behandelt.
