# Materialwerte für generische Profile: Recherche

Stand 10.11.2026. Ziel (Nutzer): Standardprofile je Materialklasse (PLA, PETG, ABS, ASA, Nylon/PA-CF …); fehlt
im Profil eines Filaments ein Wert, gilt der Wert des generischen Profils der Klasse, gekennzeichnet.
Grundlage: `Filament Tabelle v1` des Nutzers (Quelle `https://filamentdb.app/`) für E1, E3, Xt, Zt, Dichte.

**Gesucht, aber nicht belegt gefunden** (nur Suchzusammenfassungen, keine Originalartikel gelesen):
G13, S (Zwischenschichtschub), Xc, Zc, ν12/ν13 je Material.

Gefundene Einzelwerte (alle [L], Quelle prüfen, bevor sie in ein Profil gehen):

| Wert | Material | Angabe | Quelle |
| --- | --- | --- | --- |
| E, G, ν (Vollmaterial) | PLA | E = 3500, G = 1287 MPa, ν = 0,36 (isotrop, Referenz; Ursprung der Beispielwerte) | Torres et al. 2015 (ResearchGate 273914704) |
| S (Zwischenschicht) | PLA | ca. 25,7 MPa, reines Schubversagen | ResearchGate 366636186 |
| Grenzfläche | PLA | 33,75 MPa, 22,5 % unter Vollmaterial | Zusammenfassung, Quelle nicht geöffnet |
| E, ν isotrop | ABS | 2400 MPa, ν = 0,37, Fließspannung 26,84 MPa | ScienceDirect S1359836816309052 |
| Druckfestigkeit | ABS | 80 bis 90 % des Spritzgusswerts; axial größer als quer | Zusammenfassung |
| Zwischenschichtschub | PA12 (FDM) | Fließen 27,7 MPa, Bruch über 32 MPa | PMC9572911 |
| Druckfestigkeit, G | PA12 (Vollmaterial) | 49 bis 53 MPa; G = 0,50 bis 0,52 GPa | AZoM (nicht FDM) |

Nicht gefunden: ASA, PETG (Druck, Schub), PA-CF (G13, Xc, Zc), vollständige orthotrope Sätze für ABS und Nylon.
Für PLA nennen die Zusammenfassungen eine Arbeit mit allen drei Schubebenen (ScienceDirect S026382312400243X);
die Tabelle mit G12/G13/E3 ist nicht gelesen.

**Folgerung.** Für G13, S, Xc, Zc gibt es für die meisten Materialien keine belegten Werte. Ein generisches Profil
wäre dort eine Annahme [A] und trüge Datenqualität 1. Ein Weg ohne Quelle wäre z. B. Xc = Xt, Zc = Zt
(sichere Seite), ν = 0,36, G13 aus E1 und ν mit großer Streuung. Das ist ein Vorschlag, noch nicht entschieden.
