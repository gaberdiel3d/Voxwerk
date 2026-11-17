<!-- Bericht eines Recherche-Agenten vom 17.11.2026. Quellen vom Agenten gelesen, vom Programmierer NICHT nachgeprüft; was als nicht belegt steht, ist nicht belegt. Unverändert übernommen. -->

# FilaSim (filasim.com) – Recherche für Voxwerk

Stand der Recherche: 17.11.2026. Quellenlage: filasim.com ist eine reine Einzelseiten-App (HTML enthält nur den Titel "filaSim by CNC Kitchen"; keine Unterseiten für Preise, Blog oder Dokumentation). Ausgewertet wurde das öffentlich ausgelieferte JavaScript-Bundle der Webapp (Hilfetexte, Lizenzhinweis, Materialtabelle; abgerufen 17.11.2026), dazu Presse und Social Media. 3druck.com und Patreon lieferten HTTP 403 bzw. eine Cloudflare-Sperre; deren Inhalt kenne ich nur aus Suchauszügen.

## 1. Was ist FilaSim
- Kostenlose, quelloffene Browser-Anwendung für FEM-Analyse von FDM-Bauteilen und automatische Infill-/Topologieoptimierung von Stefan Hermann (CNC Kitchen). Quellen: [3druck.com](https://3druck.com/en/programs/filasim-open-source-fem-simulation-and-infill-optimization-for-fdm-printing-in-the-browser-00161290/) (nur Suchauszug), [X-Beitrag](https://x.com/CNC_Kitchen/status/2083173079329456463) ("local, free and open source"), [Patreon Sneak Peek](https://www.patreon.com/cnckitchen/posts/sneak-peek-fea-165166687). Zeitpunkt: Sommer/Herbst 2026, genaues Datum nicht belegt.
- Zielgruppe: Hobby-/Prosumer-Drucker und Simulationsprofis (Anspruch laut Berichten). Nachfolger des "Smart Infill"-Ansatzes (Repo [smartInfillGenerator](https://github.com/CNCKitchen/smartInfillGenerator)).
- Lizenz/Preis: Laut Haftungstext in der App "fully open source (AGPL-3.0)", läuft lokal im Browser, Modelle verlassen den Rechner nicht ([filasim.com](https://filasim.com/), Bundle, 17.11.2026). [builtbyfoundry.io](https://www.builtbyfoundry.io/blog/cnc-kitchen-9-apps-top-3d-printing-app-sells-printers) (Stand 10.09.2026): kostenlos, ohne Anmeldung. Im Bundle ist github.com/CNCKitchen/filaSim verlinkt; über die GitHub-API fand ich dieses Repository am 17.11.2026 nicht (404). Quellcode derzeit nicht auffindbar: nicht belegt.
- Stand: laut Berichten noch in Entwicklung.

## 2. Technik (belegt durch UI-Texte der App, Bundle 17.11.2026)
- Voxelisierung zu einem Hexaedergitter, Zellgröße einstellbar, Obergrenze 4 Mio. Zellen (Voreinstellungen 1e5 / 3e5 / 1e6). "Snap to wall" (Zellgröße teilt die Wandstärke) und "Composite skin" (Randzellen mischen Wand- und Infillsteifigkeit).
- Wände (Perimeter x Linienbreite) und Deckschichten als massive Haut; Infill als homogenisiertes Material mit E/E0 = 0,6933 * rho^1,3401 (Muster "cubic").
- Anisotropie nur im Infill: transversal isotrop, ca. 0,80-fache Steifigkeit in Baurichtung, Schubmoduln unabhängig von E und nu, "aus dem echten Slicer-Werkzeugweg homogenisiert". Nur "cubic" angeboten; Grid/Rectilinear seien tetragonal (Schub um Faktor 28 bis 86 falsch), Gyroid schwanke um +-32 Prozent.
- Ergebnisfelder: Verschiebung, von Mises, Hauptspannungen, Sicherheitsfaktoren getrennt für Material (sigma_t/sigma_vM) und Schichthaftung (sigma_t,z und tau_z; Schubfestigkeit Standard 0,6*sigma_z). Fließgrenze, Tangentenmodul, Bruchdehnung stehen in der Materialtabelle; ob damit nichtlinear gerechnet wird: nicht belegt.
- Optimierung: SIMP mit Strafexponent p=3; Konvergenz bei mittlerer |delta rho| < 0,005 zweimal; Modus "graded" (abgestufte Infill-Dichten, Boden/Deckel, Zonen) und "solid" (Bauteiltopologie mit Volumenanteil), binärer Modus; Ziel Volumenbudget oder Sicherheitsfaktor; selbsttragende Bedingung (Winkel 0 bis 90 Grad, Standard 45, laut App nur "advisory", Treppeneffekt kann lokal verletzen); Symmetrieebene; Lagerflächen erhalten; Orientierungs-Sweep.
- Ausgabe: 3MF-Projekt für den Slicer (Infill-Regionen, wall_loops, Deckschichten; Hinweise auf Bambu/Orca/Prusa), STL; Eingabe auch STEP.
- Rechenort: lokal im Browser (WebAssembly mit Threads, WebGL); keine Cloud. Löserart (CG, Mehrgitter, GPU): nicht belegt.

## 3. Materialdaten (Bundle, MPa bzw. g/cm3)
- PLA: E 3500, nu 0,35, Dichte 1,24, Festigkeit 50, in z 35, Streckgrenze 45
- PETG: E 2100, nu 0,37, 1,27, 45 / z 34, Streckgrenze 40
- ABS: E 2250, nu 0,37, 1,05, 38 / z 25, Streckgrenze 33
- ASA: E 2400, nu 0,37, 1,07, 43 / z 29, Streckgrenze 38
- außerdem Stahl S235, Alu 6061-T6, SLA-Harz.
Das sind pauschale Werte je Material, ohne Hersteller, ohne Messprotokoll. Datenquelle und Lizenz der Daten: nicht belegt (der Quelltext wäre AGPL-3.0). Als Werkstoffquelle für Voxwerk ungeeignet, nur als Plausibilitätsvergleich. Messmethode der Infill-Kurve und des Tensors ist nicht öffentlich dokumentiert.

## 4. Überschneidung und Alleinstellung
Überschneidung: SIMP p=3, Hexaedervoxel, Überhangwinkel, Z als Baurichtung, Schichthaftungsfestigkeit, Sicherheitsfaktor, 3MF-Export, Symmetrie, Lagerflächen erhalten.

Voxwerk unterscheidet sich durch:
- echte Bauteil-Topologieoptimierung mit anisotropem Vollmaterial (E1/E3, nu13), Brücken-/Überhangfilter, Zonenkonzept (aktiv/fest/leer), Mindestgröße. FilaSim zielt auf Infill-Dichteverteilung mit Slicer-Rückführung, bedienbar im Browser.
- unabhängiger Festigkeitsnachweis mit Tetraedernetz und CalculiX. FilaSim rechnet auf dem Voxelgitter und räumt den Treppeneffekt selbst ein.
- Offset-/STEP-Export (FilaSim: 3MF/STL).
- Wand/Deckschicht in FilaSim wohl isotrop (Annahme aus den Texten, nicht belegt).

Einschätzung: FilaSim ist ein kostenloser, sehr sichtbarer Maßstab für Hobby/Prosumer und drückt dort die Zahlungsbereitschaft. Ein verkaufbares Voxwerk braucht erkennbaren Mehrwert: Nachweis und Bericht, Genauigkeit, Mehrlastfälle, STEP-Ausgabe.

Ideen (nur aus öffentlichen Beschreibungen, nichts kopieren):
- Material und Schichthaftung als getrennte Sicherheitsfaktor-Felder mit Anzeige, was maßgebend ist.
- Optimierungsziel "Sicherheitsfaktor erreichen, Masse minimal" und Orientierungs-Sweep.
- Hilfetexte, die Modellgrenzen offen begründen ("Why cubic only"), schaffen Vertrauen.
- Infill-E(rho)-Kurve aus homogenisiertem echtem Werkzeugweg als Kalibrierung.
- "Rechnet lokal, Daten verlassen den Rechner nicht" als Verkaufsargument (Voxwerk ebenso).
Lizenzhinweis: AGPL-3.0, daher keinen Code übernehmen; nur Ideen.

## 5. Nicht belegt
- Genaues Veröffentlichungsdatum, Version, öffentliches Quellcode-Repository (API-Abfrage 17.11.2026 ohne Treffer).
- Löser, Parallelisierung, GPU-Nutzung, nichtlineares Verhalten.
- Datenquelle, Messmethode und Lizenz der Materialwerte.
- Preise über "kostenlos" hinaus, Roadmap, Validierung gegen Druckversuche.
- Inhalte von 3druck.com und Patreon nur über Suchauszug (Seiten gesperrt).

Quellen: [filasim.com](https://filasim.com/) (17.11.2026), [3druck.com](https://3druck.com/en/programs/filasim-open-source-fem-simulation-and-infill-optimization-for-fdm-printing-in-the-browser-00161290/), [X 1](https://x.com/CNC_Kitchen/status/2083173079329456463), [X 2](https://x.com/CNC_Kitchen/status/2082459549630349617), [Patreon](https://www.patreon.com/cnckitchen/posts/sneak-peek-fea-165166687), [builtbyfoundry.io](https://www.builtbyfoundry.io/blog/cnc-kitchen-9-apps-top-3d-printing-app-sells-printers).
