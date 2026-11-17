<!-- Bericht eines Recherche-Agenten vom 17.11.2026. Quellen vom Agenten gelesen, vom Programmierer NICHT nachgeprüft; was als nicht belegt steht, ist nicht belegt. Unverändert übernommen. -->

# Recherche: GPU-Rechnung im NX Topology Optimizer (Stand 17.11.2026)

## Bewertung der Behauptungen

**1. GPU standardmäßig, für NVIDIA CUDA gebaut: teilweise belegt (GPU), CUDA/NVIDIA nicht belegt.**
- Die Folie ist echt: `lighter.nu/sites/default/files/2022-12/heine_siemens.pdf` (Heine Foss, Siemens, "NX Topology Optimization", November 2022). Ich habe den Text von Seite 6 aus dem PDF ausgelesen: "The optimization will run on the fastest local hardware available, ie the GPU or CPU. The GPU will be used initially but it will depend on the dedicated GPU memory available and size of optimization model."
- Das stützt: GPU wird zuerst versucht, abhängig vom dedizierten GPU-Speicher und der Modellgröße. Das Wort CUDA oder NVIDIA kommt auf der Seite nicht vor (in den ausgelesenen Textströmen der ganzen Folie ebenfalls nicht gefunden, jedoch nur Textströme geprüft, keine Bilder).
- Die Community-Seite `community.sw.siemens.com/s/article/GPU-computing-of-Topology-Optimization` lieferte nur "Loading"/"CSS Error" (JavaScript-Seite, Anmeldung). Archiv (web.archive.org) war für das Werkzeug gesperrt, Suchmaschinen fanden keinen Auszug. Ob die Seite existiert und was sie sagt: nicht prüfbar.

**2. Automatischer CPU-Wechsel bei zu wenig VRAM, Hinweis unten rechts: teilweise belegt.**
- Der Wechsel bei zu wenig dediziertem GPU-Speicher folgt aus dem Folienzitat (GPU oder CPU, abhängig vom GPU-Speicher). Ein Hinweis unten rechts, die Optionen "Speed vs. Accuracy"/"Solution Balance" und ihr Zusammenhang mit dem VRAM: in keiner gefundenen Quelle bestätigt. Nicht belegt.

**3. Auch bei GPU-Rechnung wird die CPU stark mitbenutzt, beide teilen sich die Arbeit: nicht belegt.** Die Folie sagt "GPU or CPU" (entweder oder), nicht Arbeitsteilung. Kein Beleg für starke CPU-Mitnutzung.

**4. AMD-Karte: keine Beschleunigung, Rückfall auf CPU, Karte nur für Darstellung: nicht belegt.** Keine Siemens-Quelle nennt Hersteller. Nebenbefund: Siemens hat früher mit AMD (OpenCL) für NX Nastran gearbeitet (Digital Engineering 24/7, NX-Nastran-Artikel, ältere Quelle), NX Nastran 9.1 nutzte OpenCL für AMD und NVIDIA (nxn91_release_guide). Das widerlegt Behauptung 4 nicht (anderes Produkt, anderes Jahr), zeigt aber, dass "nur NVIDIA" bei Siemens nicht generell gilt.

**5. Simcenter Nastran SOL 200 rechnet klassisch auf CPU/RAM: nicht belegt, aber plausibel.** Keine Quelle nennt GPU-Unterstützung für SOL 200. GPU-Beschleunigung in NX Nastran 9.1 betraf nur Matrixzerlegung (DCMP) und Frequenzantwort (FRRD1). Die Aussage ist also eine Abwesenheit von Belegen, kein Beweis.

**6. ZLUDA und ähnliche eingestellt, für professionelle CAD nicht nutzbar: größtenteils widerlegt (für "eingestellt"), Nutzbarkeit nicht belegt.**
- 2024: AMD finanzierte und stoppte das Projekt (HPCwire, 12.08.2024, hpcwire.com/2024/08/12/amd-funds-then-quashes-cuda-emulator-project-zluda/).
- Danach neu aufgesetzt, Fokus KI-Lasten, mehrere Hersteller (Tom's Hardware). Suchauszüge: CUDA-13.1-Kompatibilität Januar 2026, cuFFT über hipFFT, ZLUDA 6 im Juni 2026 ohne kommerzielle Finanzierung (Phoronix: phoronix.com/news/ZLUDA-6-Released; Seite per Abruf 403, nur Suchauszug). Läuft also weiter, aber als unfinanziertes Nebenprojekt; Updates seltener. Unterstützt laut Auszug RX 5000 und neuer.
- Eine CAD-Anwendung wie NX über ZLUDA zu betreiben: dazu keine Quelle; ein Auszug nennt mögliche Lizenzprobleme bei kommerzieller Nutzung (unverifiziert).

**7. Konkrete Siemens-Anforderungen (Hersteller, Mindest-VRAM, CUDA-Version, Zertifizierungsliste): nicht auffindbar.** Weder Folie noch Suchergebnisse nennen Zahlen. Es gibt nur allgemeine Grafikhinweise (Siemens-Notiz "Accelerated graphics requirement", support.sw.siemens.com/en-US/okba/PL8719836; NVIDIA nennt eigene Profi-Karten als von Siemens zertifiziert, Quadro-Ära-Dokumente von images.nvidia.com). Die Zertifizierungsliste steht auf der Siemens-Support-Seite (Anmeldung); nicht abgerufen.

## Folgerungen für Voxwerk (Radeon RX 5700, 8 GB, 24 GB RAM)

**Beleg:**
- Siemens selbst beschreibt GPU-Rechnung als abhängig vom dedizierten GPU-Speicher und der Modellgröße (Folie 2022). VRAM ist also auch dort die Grenze.
- Die Forschung zeigt GPU-Topologieoptimierung als Stand der Technik (z. B. arXiv 2201.12931, 2505.02438 SOPTX), Speicher ist die wiederkehrende Grenze.
- ZLUDA lebt noch, ist aber unfinanziert und für eigene Software unnötig.

**Vermutung (nicht belegt):**
- Ob NX NVIDIA-only ist, bleibt offen; Siemens' CUDA-Bezug ist nur der Chat-Behauptung zu entnehmen.
- Eine Radeon RX 5700 (RDNA1, 8 GB) hat für ROCm/HIP unter Windows vermutlich keine offizielle Unterstützung; das habe ich nicht geprüft.
- Wenn Voxwerk-Löser (z. B. matrixfreie CG/Multigrid-Verfahren auf Voxelgittern) auf der GPU laufen sollen, wäre ein herstellerneutraler Weg (OpenCL oder Vulkan/Compute, z. B. über Bibliotheken mit mehreren Backends) robuster als CUDA. Das ist eine Entwurfsvermutung. Neue Abhängigkeiten nur nach Rückfrage und Lizenzprüfung.
- 8 GB VRAM begrenzen die Voxelzahl ähnlich wie bei Siemens; mit 24 GB RAM liegt die CPU-Grenze höher. Ein Nutzen hängt vom Messwert ab (Zeit je Löserdurchlauf CPU gegenüber GPU auf dieser Karte).

**Empfehlung zur Priorität:** Aus der Recherche folgt kein Zwang zu CUDA. Ein erster Schritt wäre eine Messung auf der vorhandenen Karte mit einem herstellerneutralen Backend, bevor Hersteller festgelegt werden.

## Quellenliste
- Heine Foss, Siemens, "NX Topology Optimization", 11/2022: https://lighter.nu/sites/default/files/2022-12/heine_siemens.pdf (Seite 6 ausgelesen, 17.11.2026)
- Siemens Community-Artikel (nicht abrufbar): https://community.sw.siemens.com/s/article/GPU-computing-of-Topology-Optimization
- HPCwire, 12.08.2024: https://www.hpcwire.com/2024/08/12/amd-funds-then-quashes-cuda-emulator-project-zluda/
- Phoronix ZLUDA 6 (Suchauszug): https://phoronix.com/news/ZLUDA-6-Released
- Siemens Accelerated graphics requirement: https://support.sw.siemens.com/en-US/okba/PL8719836/Accelerated-graphics-requirement/index.html
- NX Nastran 9.1 Release Guide (OpenCL, DCMP/FRRD1): https://support.industrysoftware.automation.siemens.com/docs/nastran/v91/nxn91_release_guide.pdf
